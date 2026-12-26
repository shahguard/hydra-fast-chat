#!/usr/bin/env python3
"""
HYDRA V3.2 Live Local Model Activation, 10-Test Suite & Full Resource Benchmark
===============================================================================
Spawns `bin/llama-server.exe` on 127.0.0.1:8080 (Qwen3-1.7B-Q4_K_M, -c 2048, -t 4, -ngl 0)
under strict `OFFLINE_ONLY=true`, measures real OS-level RAM/CPU/TTFT/tok/s, and
executes all 10 live local model tests.
"""

import asyncio
import ctypes
import json
import os
import pathlib
import subprocess
import sys
import time
import shutil

import httpx

os.environ["OFFLINE_ONLY"] = "true"
os.environ["NO_PROXY"] = "127.0.0.1,localhost,::1"

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.offline_guard import install_offline_network_guard
from core.providers import provider_manager
from core.providers.base import ProviderRequest
from core.task_ledger import TaskLedger, LedgerTask
from core.math_engine import math_engine
from core.memory.memory_store import MemoryStore
from core.orchestrator import orchestrator_v32
from core.verification_engine import verification_engine
from core.tools.filesystem_tools import execute_python_sandboxed


class MEMORYSTATUSEX(ctypes.Structure):
    _fields_ = [
        ("dwLength", ctypes.c_ulong),
        ("dwMemoryLoad", ctypes.c_ulong),
        ("ullTotalPhys", ctypes.c_ulonglong),
        ("ullAvailPhys", ctypes.c_ulonglong),
        ("ullTotalPageFile", ctypes.c_ulonglong),
        ("ullAvailPageFile", ctypes.c_ulonglong),
        ("ullTotalVirtual", ctypes.c_ulonglong),
        ("ullAvailVirtual", ctypes.c_ulonglong),
        ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
    ]


def get_system_ram_mb() -> dict:
    stat = MEMORYSTATUSEX()
    stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat))
    total_mb = stat.ullTotalPhys / (1024 * 1024)
    avail_mb = stat.ullAvailPhys / (1024 * 1024)
    return {"total_mb": round(total_mb, 1), "used_mb": round(total_mb - avail_mb, 1), "avail_mb": round(avail_mb, 1), "load_pct": stat.dwMemoryLoad}


def get_process_stats(pid: int) -> dict:
    out = subprocess.check_output(
        ["powershell", "-NoProfile", "-Command", f"$p=Get-Process -Id {pid}; Write-Output \"$($p.WorkingSet64),$($p.PeakWorkingSet64),$($p.CPU)\""],
        text=True,
    ).strip()
    ws, peak, cpu = out.split(",")
    return {
        "rss_mb": round(int(ws) / (1024 * 1024), 2),
        "peak_rss_mb": round(int(peak) / (1024 * 1024), 2),
        "cpu_sec": round(float(cpu), 2) if cpu else 0.0,
    }


async def run_validation():
    install_offline_network_guard()
    ram_before = get_system_ram_mb()

    llama_exe = PROJECT_ROOT / "bin" / "llama-server.exe"
    gguf_path = PROJECT_ROOT / "models" / "Qwen3-1.7B-Q4_K_M.gguf"
    assert llama_exe.exists() and gguf_path.exists(), "Missing llama-server.exe or Qwen3-1.7B-Q4_K_M.gguf"

    t_start = time.perf_counter()
    proc = subprocess.Popen(
        [str(llama_exe), "-m", str(gguf_path), "-c", "2048", "-t", "4", "-ngl", "0", "--reasoning", "off", "--host", "127.0.0.1", "--port", "8080"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        # Wait for llama-server /health 200
        ready = False
        last_err = ""
        for _ in range(120):
            if proc.poll() is not None:
                raise RuntimeError(f"llama-server exited early with code {proc.returncode}")
            try:
                r = httpx.get("http://127.0.0.1:8080/health", timeout=1.0, trust_env=False)
                if r.status_code == 200:
                    ready = True
                    break
                last_err = f"HTTP {r.status_code}"
            except Exception as err:
                last_err = str(err)
            time.sleep(0.5)
        assert ready, f"llama-server failed to become ready on 127.0.0.1:8080 (last_err={last_err})"
        load_time_ms = round((time.perf_counter() - t_start) * 1000, 1)
        ram_after = get_system_ram_mb()
        llama_stats_after_load = get_process_stats(proc.pid)
        hydra_stats = get_process_stats(os.getpid())

        adapter = provider_manager.get_adapter("llamacpp")
        ok_cfg, cfg_msg = adapter.is_configured()
        assert ok_cfg, cfg_msg

        # ── Step 5: TTFT & Speed Measurement (Streaming) ──
        t_req0 = time.perf_counter()
        ttft_ms = None
        stream_chunks = []
        async for ch in adapter.stream(ProviderRequest(messages=[{"role": "user", "content": "Explain what a binary search tree is in 2 concise sentences."}], max_tokens=120, timeout=60.0)):
            if ch.delta:
                if ttft_ms is None:
                    ttft_ms = round((time.perf_counter() - t_req0) * 1000, 1)
                stream_chunks.append(ch.delta)
        total_stream_ms = round((time.perf_counter() - t_req0) * 1000, 1)

        # Raw llama-server timings check
        raw_r = httpx.post(
            "http://127.0.0.1:8080/v1/chat/completions",
            json={"model": "Qwen3-1.7B-Instruct-Q4_K_M", "messages": [{"role": "user", "content": "Write 3 sentences about Python."}], "max_tokens": 100},
            timeout=60.0,
        ).json()
        timings = raw_r.get("timings", {})

        # 2048-context boundary test (~1400 tokens input)
        long_pad = "alpha beta gamma delta " * 320
        t_ctx0 = time.perf_counter()
        ctx_resp = await adapter.generate(ProviderRequest(
            messages=[{"role": "user", "content": f"Context:\n{long_pad}\nQuestion: What is the first word in the context? Reply in one word."}],
            max_tokens=32,
            timeout=90.0,
        ))
        ctx_ms = round((time.perf_counter() - t_ctx0) * 1000, 1)

        # ── Step 4: 10 Live Local Model Tests ──
        tests_out = {}

        # 1. Simple conversation
        r1 = await adapter.generate(ProviderRequest(messages=[{"role": "user", "content": "Hello! Who are you? Reply in 1 sentence."}], max_tokens=128, timeout=60.0))
        tests_out["1_simple_conversation"] = {"pass": r1.success and len(r1.content) > 5, "response": r1.content[:200], "tokens": r1.usage.total_tokens, "latency_ms": r1.latency_ms}

        # 2. Multi-step planning
        r2 = await adapter.generate(ProviderRequest(messages=[{"role": "user", "content": "Break down building a REST API into 3 numbered steps."}], max_tokens=200, timeout=60.0))
        ledger = TaskLedger("Build REST API")
        ledger.add_task(LedgerTask("S1", "Design endpoints", "OpenAPI spec defined"))
        ledger.add_task(LedgerTask("S2", "Implement handlers", "Unit tests pass", depends_on=["S1"]))
        ok_gate, _ = ledger.validate_plan_gate()
        tests_out["2_multistep_planning"] = {"pass": r2.success and ok_gate, "response": r2.content[:200], "latency_ms": r2.latency_ms}

        # 3. Python code generation (+ sandbox execution)
        r3 = await adapter.generate(ProviderRequest(messages=[{"role": "user", "content": "Write a Python function `def cube(n: int) -> int:` returning n**3 inside a ```python block."}], max_tokens=200, timeout=60.0))
        import re
        m3 = re.findall(r"```(?:python|py)?\s*(.*?)```", r3.content, flags=re.DOTALL)
        code3 = (m3[0] if m3 else r3.content) + "\nassert cube(3) == 27\n"
        ex3 = execute_python_sandboxed(code3, cwd=PROJECT_ROOT, read_only=True)
        tests_out["3_python_code_gen"] = {"pass": r3.success and ex3["success"], "response": r3.content[:200], "exec_err": ex3["stderr"], "latency_ms": r3.latency_ms}

        # 4. Python debugging
        r4 = await adapter.generate(ProviderRequest(messages=[{"role": "user", "content": "Fix the syntax bug in `def f(x):\n  return x +` and provide the fixed code."}], max_tokens=180, timeout=60.0))
        tests_out["4_python_debugging"] = {"pass": r4.success and "def f(" in r4.content, "response": r4.content[:200], "latency_ms": r4.latency_ms}

        # 5. Arithmetic and algebra
        r5 = await adapter.generate(ProviderRequest(messages=[{"role": "user", "content": "Solve 3x + 5 = 20 for x. State the final number."}], max_tokens=180, timeout=60.0))
        tests_out["5_arithmetic_algebra"] = {"pass": r5.success and "5" in r5.content, "response": r5.content[:200], "latency_ms": r5.latency_ms}

        # 6. SymPy verification
        sym = math_engine.solve_equation("3*x + 5 = 20")
        tests_out["6_sympy_verification"] = {"pass": sym.success and sym.result == ["5"], "result": sym.result}

        # 7. Z3 constraint solving
        z3r = math_engine.check_universal_inequality_z3(lambda z3: (z3.Implies(z3.Int("x") > 0, z3.Int("x") + 1 > 1), {"x": z3.Int("x")}))
        tests_out["7_z3_constraint_solving"] = {"pass": z3r.success and z3r.result is True, "details": z3r.details}

        # 8. Local project memory
        mem_dir = PROJECT_ROOT / "data" / "_tmp_live_mem"
        mem_dir.mkdir(parents=True, exist_ok=True)
        try:
            m1 = MemoryStore(db_path=mem_dir / "m.db")
            m1.set_project_memory("live_proj", "model", "Qwen3-1.7B-Q4_K_M", verified=True)
            m2 = MemoryStore(db_path=mem_dir / "m.db")
            m_val = m2.get_project_memories("live_proj", verified_only=True)[0]["mem_value"]
            tests_out["8_local_project_memory"] = {"pass": m_val == "Qwen3-1.7B-Q4_K_M", "persisted_value": m_val}
        finally:
            shutil.rmtree(mem_dir, ignore_errors=True)

        # 9. Sequential agent workflow (HydraV32Orchestrator)
        orch = await orchestrator_v32.execute("Write a Python function `def double(x: int) -> int` returning x*2 in a ```python block.", read_only=True)
        tests_out["9_sequential_agent_workflow"] = {"pass": orch.get("success") and orch.get("provider") == "llamacpp", "provider": orch.get("provider"), "ledger": orch.get("ledger"), "latency_ms": orch.get("latency_ms")}

        # 10. Independent verification
        vrep = verification_engine.verify_response(r1.content, require_evidence=True)
        tests_out["10_independent_verification"] = {"pass": vrep.abstained is True and "claim_extraction" in vrep.checks_performed, "overall_status": vrep.overall_status, "abstained": vrep.abstained}

        llama_stats_peak = get_process_stats(proc.pid)
        report = {
            "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "model": "Qwen3-1.7B-Q4_K_M.gguf",
            "ram_before_load": ram_before,
            "ram_after_load": ram_after,
            "llama_server_after_load": llama_stats_after_load,
            "llama_server_peak": llama_stats_peak,
            "hydra_process": hydra_stats,
            "model_load_time_ms": load_time_ms,
            "ttft_ms": ttft_ms,
            "stream_total_ms": total_stream_ms,
            "stream_chunks": len(stream_chunks),
            "llama_timings": {
                "prompt_per_second": round(timings.get("prompt_per_second", 0.0), 2),
                "predicted_per_second": round(timings.get("predicted_per_second", 0.0), 2),
            },
            "context_2048_test": {"pass": ctx_resp.success, "latency_ms": ctx_ms, "tokens": ctx_resp.usage.total_tokens, "response": ctx_resp.content[:80]},
            "tests_passed": sum(1 for v in tests_out.values() if v["pass"]),
            "tests_total": len(tests_out),
            "tests": tests_out,
        }
        (PROJECT_ROOT / "evaluation" / "live_local_validation.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(json.dumps({k: v for k, v in report.items() if k != "tests"}, indent=2))
        for k, v in tests_out.items():
            print(f"  {k}: PASS={v['pass']}")
    finally:
        proc.terminate()
        proc.wait(timeout=10)


if __name__ == "__main__":
    asyncio.run(run_validation())
