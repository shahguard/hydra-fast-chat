"""HYDRA ONE Sequential `llama-server` Process Loader (`hydra_one/models/loader.py`).

Enforces `max_concurrent_models=1` in sequential mode, measures real load time,
unload time, inference latency, and process RAM, and verifies process exit on unload.
"""

from __future__ import annotations

import pathlib
import subprocess
import threading
import time
from dataclasses import dataclass
from typing import Any, Dict, Optional

import httpx

from hydra_one.models.registry import ModelEntry, PROJECT_ROOT
from hydra_one.models.resource_policy import get_process_ram_mb, get_system_memory


class ModelLoadError(RuntimeError):
    """Raised when llama-server fails to start, pass health check, or model file is missing."""


class ConcurrentModelViolationError(RuntimeError):
    """Raised if a second model load is attempted while another model is resident in sequential mode."""


@dataclass
class LoadedModelState:
    role: str
    name: str
    pid: int
    port: int
    load_time_ms: float
    ram_mb: float
    host_ram_pct: float


class LlamaServerProcessManager:
    """Manages one active `llama-server.exe` child process at a time."""

    def __init__(
        self,
        *,
        server_binary: Optional[pathlib.Path] = None,
        host: str = "127.0.0.1",
        port: int = 18080,
        threads: int = 4,
        gpu_layers: int = 0,
        max_concurrent_models: int = 1,
    ) -> None:
        self.server_binary = pathlib.Path(server_binary or (PROJECT_ROOT / "bin" / "llama-server.exe"))
        self.host = host
        self.port = int(port)
        self.threads = int(threads)
        self.gpu_layers = int(gpu_layers)
        self.max_concurrent_models = int(max_concurrent_models)
        self._lock = threading.Lock()
        self._proc: Optional[subprocess.Popen] = None
        self._active: Optional[LoadedModelState] = None

    @property
    def active_model(self) -> Optional[LoadedModelState]:
        return self._active

    def is_resident(self) -> bool:
        return self._proc is not None and self._proc.poll() is None

    def health_check(self, timeout: float = 2.0) -> bool:
        if not self.is_resident():
            return False
        try:
            r = httpx.get(f"http://{self.host}:{self.port}/health", timeout=timeout, trust_env=False)
            return r.status_code == 200
        except Exception:
            return False

    def load(self, entry: ModelEntry, *, startup_timeout_sec: float = 45.0, cancel_check=None) -> LoadedModelState:
        with self._lock:
            if self.max_concurrent_models <= 1 and self.is_resident():
                raise ConcurrentModelViolationError(
                    f"Sequential mode forbids loading '{entry.name}' while '{self._active.name}' (pid={self._active.pid}) is resident."
                )
            if not self.server_binary.exists():
                raise ModelLoadError(f"llama-server binary not found: {self.server_binary}")
            if not entry.exists():
                raise ModelLoadError(f"Model file not found: {entry.path}")

            t0 = time.perf_counter()
            cmd = [
                str(self.server_binary),
                "-m", str(entry.path),
                "-c", str(entry.context_length),
                "-np", "1",
                "-t", str(self.threads),
                "-ngl", str(self.gpu_layers),
                "-ctk", "q8_0",
                "-ctv", "q8_0",
                "--reasoning", "off",
                "--host", self.host,
                "--port", str(self.port),
            ]
            proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            self._proc = proc

            deadline = time.perf_counter() + startup_timeout_sec
            ready = False
            while time.perf_counter() < deadline:
                if cancel_check and cancel_check():
                    proc.terminate()
                    proc.wait(timeout=5.0)
                    self._proc = None
                    raise ModelLoadError(f"Model load cancelled for '{entry.name}'")
                if proc.poll() is not None:
                    self._proc = None
                    raise ModelLoadError(f"llama-server exited early (rc={proc.returncode}) for '{entry.path}'")
                try:
                    r = httpx.get(f"http://{self.host}:{self.port}/health", timeout=1.5, trust_env=False)
                    if r.status_code == 200:
                        ready = True
                        break
                except Exception:
                    pass
                time.sleep(0.25)

            if not ready:
                proc.terminate()
                try:
                    proc.wait(timeout=5.0)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
                self._proc = None
                raise ModelLoadError(f"llama-server health timeout after {startup_timeout_sec}s for '{entry.name}'")

            load_ms = round((time.perf_counter() - t0) * 1000, 2)
            ram_mb = get_process_ram_mb(proc.pid)
            host_pct = get_system_memory()["load_pct"]
            state = LoadedModelState(
                role=entry.role,
                name=entry.name,
                pid=proc.pid,
                port=self.port,
                load_time_ms=load_ms,
                ram_mb=ram_mb,
                host_ram_pct=host_pct,
            )
            self._active = state
            return state

    def unload(self, timeout_sec: float = 10.0) -> Dict[str, Any]:
        with self._lock:
            if self._proc is None:
                self._active = None
                return {"unloaded": False, "unload_time_ms": 0.0, "pid": None, "exited": True}
            proc = self._proc
            pid = proc.pid
            t0 = time.perf_counter()
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=timeout_sec)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
            unload_ms = round((time.perf_counter() - t0) * 1000, 2)
            exited = proc.poll() is not None
            self._proc = None
            self._active = None
            return {"unloaded": True, "unload_time_ms": unload_ms, "pid": pid, "exited": exited}

    def infer(self, prompt: str, *, system: str = "", max_tokens: int = 128, temperature: float = 0.0, timeout: float = 60.0) -> Dict[str, Any]:
        if not self.is_resident() or self._active is None:
            raise ModelLoadError("No model is currently resident in LlamaServerProcessManager.")
        msgs = []
        if system:
            msgs.append({"role": "system", "content": system})
        msgs.append({"role": "user", "content": prompt})
        t0 = time.perf_counter()
        r = httpx.post(
            f"http://{self.host}:{self.port}/v1/chat/completions",
            json={"model": self._active.name, "messages": msgs, "temperature": temperature, "max_tokens": max_tokens},
            timeout=timeout,
            trust_env=False,
        )
        r.raise_for_status()
        lat_ms = round((time.perf_counter() - t0) * 1000, 2)
        data = r.json()
        content = data["choices"][0]["message"]["content"].strip()
        usage = data.get("usage", {})
        return {
            "content": content,
            "model": self._active.name,
            "role": self._active.role,
            "latency_ms": lat_ms,
            "completion_tokens": int(usage.get("completion_tokens", 0)),
            "ram_mb": get_process_ram_mb(self._active.pid),
        }
