"""
Data Distiller — Asynchronous Parallel Execution Matrix for Synthetic Data Generation.

Pipeline for one seed prompt:
  1. REASONING GENERATORS:
     - Google Antigravity Agent (Premium Gemini 3.5 Pro with HIGH thinking)
  2. DISTILLATION:
     - Google Antigravity Agent (Premium Gemini 3.5 Pro with HIGH thinking) critiques,
       extracts clean chain-of-thought tokens, fixes flaws
  3. COMPILER: Saves validated (instruction, thought, output) triples to JSONL
"""

import asyncio
import hashlib
import json
import os
import pathlib
import time
from datetime import datetime

# ── Config Manager ──
from core.config_manager import c, print_header

# ── AST Context Optimizer (codebase skeleton map) ──
try:
    from core.context_optimizer import get_codebase_context
    _HAVE_CONTEXT_OPTIMIZER = True
except ImportError:
    _HAVE_CONTEXT_OPTIMIZER = False

    def get_codebase_context(target_dir: str = ".", max_chars: int = 6000) -> str:
        """Fallback no-op for when context_optimizer is unavailable."""
        return ""


# ──────────────────────────────────────────────────────────────────────
# OUTPUT DIR
# ──────────────────────────────────────────────────────────────────────

OUTPUT_DIR = pathlib.Path("data") / "synthetic_train"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
JSONL_PATH = OUTPUT_DIR / "hydra_core_alpha.jsonl"


# ──────────────────────────────────────────────────────────────────────
# PROMPT TEMPLATES
# ──────────────────────────────────────────────────────────────────────

_REASONING_BASE_PROMPT = (
    "You are a world-class reasoning engine operating in an agentic tool-driven loop. "
    "Given a complex query, follow this strict execution cycle:\n\n"
    "<plan>\n"
    "  Break down the engineering task into sequential sub-tasks.\n"
    "  State your plan explicitly before executing any tool.\n"
    "</plan>\n\n"
    "<context>\n"
    "  Before modifying files, request the AST-level codebase skeleton map\n"
    "  to understand class hierarchies, function signatures, and file organization.\n"
    "  This prevents token bloat while ensuring complete file awareness.\n"
    "</context>\n\n"
    "<execute>\n"
    "  Generate precise unified-diff blocks (git-diff style) instead of rewriting\n"
    "  entire files. Produce minimal, targeted diffs.\n"
    "</execute>\n\n"
    "<verify>\n"
    "  After each change, run the compiler, linter, or test suite to verify correctness.\n"
    "  Only proceed to the next sub-task if verification passes.\n"
    "</verify>\n\n"
    "Show ALL intermediate reasoning, including your chain-of-thought, "
    "assumptions, verification steps, and final answer. Be thorough and precise."
)

DISTILLATION_SYSTEM_PROMPT = (
    "You are a reasoning distillation expert operating in an agentic tool-driven loop. "
    "Your job is to analyze the provided 'Raw Reasoning' output and produce a refined, "
    "structured distillation that teaches tool-aware behavior.\n\n"
    "1. Identify any logical flaws, omissions, or errors in the reasoning.\n"
    "2. Decompose the problem-solving process into clean, explicit step-by-step reasoning.\n"
    "3. Extract the pure chain-of-thought tokens — the actual cognitive pathway — "
    "and output it under 'thought'.\n"
    "4. Produce a polished, final answer (the 'output') that is self-contained and correct.\n"
    "5. When code is involved, instruct the model to use unified diffs for modifications\n"
    "   and verify with compiler/linter after each change.\n\n"
    "Output format (strict JSON, no markdown):\n"
    '{\n'
    '  "thought": "Step-by-step chain-of-thought reasoning...",\n'
    '  "output": "Pristine final answer..."\n'
    '}\n\n'
    "Respond with ONLY the JSON object, nothing else."
)


# ── Codebase skeleton enrichment for code/implementation seeds ──
_CODEBASE_SKELETON = None

def _get_codebase_skeleton() -> str:
    """Lazy-load and cache the codebase skeleton map for context enrichment."""
    global _CODEBASE_SKELETON
    if _CODEBASE_SKELETON is None and _HAVE_CONTEXT_OPTIMIZER:
        try:
            _CODEBASE_SKELETON = get_codebase_context(target_dir=".", max_chars=5500)
            if _CODEBASE_SKELETON.strip():
                print(f"  {c('GRAY', '[Context] Codebase skeleton map loaded')}")
        except Exception:
            _CODEBASE_SKELETON = ""
    return _CODEBASE_SKELETON or ""


def _build_reasoning_prompt(seed_prompt: str) -> str:
    """
    Build the reasoning system prompt, optionally enriched with the
    codebase skeleton map if the seed involves code/architecture.
    """
    code_keywords = [
        "code", "implement", "class", "parser", "program",
        "syntax", "debug", "hash map", "consensus", "protocol",
        "architecture", "lock-free", "concurrent", "pipeline",
        "write a ", "design a ", "implement a", "generate code",
        "python", "rust", "go ", "golang", "typescript",
    ]

    anti_keywords = [
        "central limit theorem", "quadratic reciprocity", "prime number theorem",
        "riemann zeta", "legendre symbol", "gauss's lemma", "euler product",
        "characteristic function", "generating function", "partial fraction",
        "fibonacci", "quadratic formula", "coefficient extraction",
        "convergence analysis", "variational lower bound",
        "tcp congestion control", "bbr's bandwidth", "cubic's cubic",
    ]

    prompt_lower = seed_prompt.lower()

    if any(ak in prompt_lower for ak in anti_keywords):
        return _REASONING_BASE_PROMPT

    has_code_context = any(kw in prompt_lower for kw in code_keywords)

    if not has_code_context:
        return _REASONING_BASE_PROMPT

    skeleton = _get_codebase_skeleton()
    if not skeleton:
        return _REASONING_BASE_PROMPT

    return (
        _REASONING_BASE_PROMPT.rstrip("\n") + "\n\n"
        "─── PROJECT CODEBASE SKELETON (reference) ───\n"
        f"{skeleton}\n"
        "─────────────────────────────────────────────\n\n"
        "The above is a compressed map of the project's codebase. "
        "Use it to understand existing APIs, classes, and architecture "
        "when generating code or implementation solutions. "
        "You may reference specific files from the skeleton by name."
    )


# ──────────────────────────────────────────────────────────────────────
# REASONING GENERATION (Premium Google Antigravity SDK)
# ──────────────────────────────────────────────────────────────────────

async def generate_all_reasoning(seed_prompt: str) -> list:
    """
    Launch reasoning generation using premium Google Antigravity SDK.
    """
    from google.antigravity import Agent, LocalAgentConfig
    from google.antigravity.types import GenerationConfig

    print(f"    {c('CYAN', '[Reasoning]')} Antigravity Agent generating...")
    reasoning_prompt = _build_reasoning_prompt(seed_prompt)

    config = LocalAgentConfig(
        system_instructions=reasoning_prompt,
        generation_config=GenerationConfig(thinking_level="HIGH")
    )
    try:
        async with Agent(config) as agent:
            response = await agent.chat(seed_prompt)
        
        if response.startswith("[Error]"):
            print(f"    {c('RED', f'  [Reasoning] Antigravity FAILED: {response[:60]}')}")
            return []

        print(f"    {c('GREEN', f'  [Reasoning] Antigravity OK ({len(response)} chars)')}")
        return [{"source": "google_antigravity", "prompt": seed_prompt, "response": response, "success": True, "error": ""}]
    except Exception as e:
        print(f"    {c('RED', f'  [Reasoning] Antigravity EXCEPTION: {e}')}")
        return []


# ──────────────────────────────────────────────────────────────────────
# DISTILLATION (Premium Google Antigravity SDK)
# ──────────────────────────────────────────────────────────────────────

def _parse_distillation_response(response: str, source: str, prompt: str, raw_text: str) -> dict:
    """Shared JSON parser for distillation responses."""
    try:
        json_str = response.strip()
        # Look for the JSON block using a robust substring find
        if "{" in json_str:
            start_idx = json_str.find("{")
            end_idx = json_str.rfind("}")
            if end_idx > start_idx:
                json_str = json_str[start_idx:end_idx + 1]

        json_str = json_str.replace(",\n}", "\n}").replace(",\n]", "\n]")

        parsed = json.loads(json_str)
        thought = parsed.get("thought", "")
        output = parsed.get("output", "")

        if thought and output:
            print(f"    {c('GREEN', f'  [Distill] {source} distilled OK')}")
            return {
                "instruction": prompt,
                "thought": thought,
                "output": output,
                "success": True,
                "error": "",
            }
        else:
            print(f"    {c('YELLOW', f'  [Distill] {source} partial JSON — missing thought/output')}")
            if output and not thought:
                thought = raw_text[:2000]
                return {
                    "instruction": prompt,
                    "thought": thought,
                    "output": output,
                    "success": True,
                    "error": "",
                }

    except json.JSONDecodeError:
        print(f"    {c('YELLOW', f'  [Distill] {source} JSON parse failed — using raw')}")
        return {
            "instruction": prompt,
            "thought": raw_text[:3000],
            "output": response[:2000],
            "success": True,
            "error": "json_fallback",
        }

    return {"instruction": prompt, "thought": "", "output": "", "success": False, "error": "parse_failed"}


async def distill_reasoning(raw_reasoning: dict) -> dict:
    """
    Pass a reasoning output to Gemini for chain-of-thought extraction using premium Google Antigravity SDK.
    """
    import traceback
    from google.antigravity import Agent, LocalAgentConfig
    from google.antigravity.types import GenerationConfig

    source = raw_reasoning["source"]
    prompt = raw_reasoning["prompt"]
    raw_text = raw_reasoning["response"]

    distill_prompt = (
        f"Raw Reasoning from {source}:\n\n"
        f"{raw_text}\n\n"
        f"Original Query: {prompt}\n\n"
        f"Apply the distillation process as instructed. "
        f"Output ONLY a raw, un-fenced JSON object. Ensure the output strictly conforms to the requested schema. "
        f"Wrap the JSON fields cleanly and ensure no markdown surrounding the JSON payload."
    )

    print(f"    {c('MAGENTA', '[Distill]')} {source} -> Antigravity Distiller...")

    config = LocalAgentConfig(
        system_instructions=DISTILLATION_SYSTEM_PROMPT,
        generation_config=GenerationConfig(thinking_level="HIGH")
    )
    try:
        async with Agent(config) as agent:
            response = await agent.chat(distill_prompt)
        
        if not response.startswith("[Error]"):
            result = _parse_distillation_response(response, source, prompt, raw_text)
            if result["success"]:
                return result
        
        print(f"    {c('RED', f'  [Distill] Antigravity failed: {response[:100]}')}")
        return {"instruction": prompt, "thought": "", "output": "", "success": False, "error": response}
    except Exception as e:
        print(f"    {c('RED', f'  [Distill] Antigravity exception: {e}')}")
        traceback.print_exc()
        return {"instruction": prompt, "thought": "", "output": "", "success": False, "error": str(e)}



async def distill_all(reasoning_results: list, seed_prompt: str) -> list:
    """Distill all successful reasoning results in parallel."""
    if not reasoning_results:
        return [{
            "instruction": seed_prompt,
            "thought": "",
            "output": "",
            "success": False,
            "error": "no_reasoning_input",
        }]

    tasks = [distill_reasoning(r) for r in reasoning_results]
    results = await asyncio.gather(*tasks)
    return [r for r in results if r["success"]]


# ──────────────────────────────────────────────────────────────────────
# DATASET COMPILER
# ──────────────────────────────────────────────────────────────────────

def compile_records(distilled: list, seed_prompt: str) -> list:
    """
    Compile validated records into the standardized format.
    Deduplicates by hashing (instruction + thought).
    """
    seen_hashes = set()
    records = []

    for d in distilled:
        instr = d.get("instruction", seed_prompt)
        thought = d.get("thought", "")
        output = d.get("output", "")

        if not output and not thought:
            continue

        # Safely convert dict/list structures to raw strings before slicing
        safe_thought = json.dumps(thought) if isinstance(thought, (dict, list)) else str(thought)
        safe_output = json.dumps(output) if isinstance(output, (dict, list)) else str(output)

        content_hash = hashlib.md5(
            (instr + safe_thought[:500] + safe_output[:500]).encode("utf-8")
        ).hexdigest()

        if content_hash in seen_hashes:
            continue
        seen_hashes.add(content_hash)

        record = {
            "problem": instr,
            "instruction": instr,
            "thought": thought,
            "output": output,
            "provenance": {
                "source": "synthetic_distillation",
                "generator": d.get("source", "antigravity_gemini"),
                "verified": False,
                "timestamp": time.time(),
            },
        }
        records.append(record)

    return records



def append_to_jsonl(records: list):
    """Append compiled records to the JSONL dataset file."""
    count = 0
    with open(JSONL_PATH, "a", encoding="utf-8") as f:
        for rec in records:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            count += 1
    return count


def get_dataset_stats() -> dict:
    """Return statistics about the current dataset."""
    if not JSONL_PATH.exists():
        return {"total_records": 0, "file_size_kb": 0}
    total = sum(1 for _ in open(JSONL_PATH, "r", encoding="utf-8"))
    size_kb = JSONL_PATH.stat().st_size / 1024
    return {"total_records": total, "file_size_kb": round(size_kb, 1)}


# ──────────────────────────────────────────────────────────────────────
# FULL DISTILLATION PIPELINE FOR ONE SEED
# ──────────────────────────────────────────────────────────────────────

async def distill_seed(seed_prompt: str, seed_index: int = 0) -> dict:
    """
    Execute the full pipeline for a single seed prompt.
    Returns summary dict.
    """
    print(f"\n  {c('BOLD', '─' * 55)}")
    print(f"  Seed #{seed_index + 1}: {c('BOLD', seed_prompt[:60])}")
    print(f"  {c('BOLD', '─' * 55)}")

    # Phase 1: Generate reasoning
    print(f"\n  {c('CYAN', 'Phase 1: Reasoning Generation')}")
    t1 = time.time()
    reasoning_results = await generate_all_reasoning(seed_prompt)
    t1_elapsed = time.time() - t1
    print(f"  {c('GREEN', f'  -> {len(reasoning_results)} reasoning outputs in {t1_elapsed:.1f}s')}")

    # Phase 2: Distill
    print(f"\n  {c('CYAN', 'Phase 2: Distillation')}")
    t2 = time.time()
    distilled = await distill_all(reasoning_results, seed_prompt)
    t2_elapsed = time.time() - t2
    print(f"  {c('GREEN', f'  -> {len(distilled)} distilled records in {t2_elapsed:.1f}s')}")

    # Phase 3: Compile
    records = compile_records(distilled, seed_prompt)
    added = append_to_jsonl(records)
    stats = get_dataset_stats()

    added_msg = f"+{added} records written to {JSONL_PATH.name}"
    stats_msg = f"Dataset now: {stats['total_records']} records ({stats['file_size_kb']} KB)"
    print(f"\n  {c('GREEN', added_msg)}")
    print(f"  {c('GRAY', stats_msg)}")

    return {
        "seed": seed_prompt[:80],
        "reasoning_count": len(reasoning_results),
        "distilled_count": len(distilled),
        "records_added": added,
        "total_records": stats["total_records"],
        "time_seconds": round(t1_elapsed + t2_elapsed, 1),
    }