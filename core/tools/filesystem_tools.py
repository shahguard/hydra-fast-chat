#!/usr/bin/env python3
"""
HYDRA Real-World Filesystem & Sandboxed Code Execution Tools (Phase H)
======================================================================
Provides workspace-isolated filesystem operations and subprocess code execution
with strict read-only (`LEVEL 0`) guards, timeouts, and output caps.
"""

import os
import sys
import subprocess
import pathlib
from typing import Any, Dict, List, Optional

from core.mcp_runtime import McpSecurityPolicy

SKIP_DIRS = {".venv", "__pycache__", ".git", "node_modules", "unsloth"}


def search_workspace_files(
    root: pathlib.Path,
    keywords: Optional[List[str]] = None,
    limit: int = 20,
    policy: Optional[McpSecurityPolicy] = None,
) -> List[str]:
    """Search workspace files safely without traversing .venv or .git."""
    root_res = pathlib.Path(root).resolve()
    if policy is not None:
        ok, reason = policy.is_path_permitted(str(root_res))
        if not ok:
            raise PermissionError(f"Security Sandbox Breach: {reason}")

    matches: List[str] = []
    for dirpath, dirnames, filenames in os.walk(root_res):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for fname in filenames:
            fp = pathlib.Path(dirpath) / fname
            if not keywords or any(kw.lower() in fname.lower() for kw in keywords):
                matches.append(str(fp.relative_to(root_res)))
                if len(matches) >= limit:
                    return matches
    return matches


def read_workspace_file(
    file_path: pathlib.Path,
    policy: McpSecurityPolicy,
    max_chars: int = 32000,
) -> str:
    """Safely read a file within allowed workspace roots."""
    ok, reason = policy.is_path_permitted(str(file_path))
    if not ok:
        raise PermissionError(f"Security Sandbox Breach: {reason}")
    p = pathlib.Path(file_path).resolve()
    if not p.exists() or not p.is_file():
        raise FileNotFoundError(f"File not found: {file_path}")
    text = p.read_text(encoding="utf-8", errors="replace")
    if len(text) > max_chars:
        return text[:max_chars] + f"\n...[truncated {len(text) - max_chars} chars]"
    return text


def write_workspace_file(
    file_path: pathlib.Path,
    content: str,
    policy: McpSecurityPolicy,
    read_only: bool = True,
) -> Dict[str, Any]:
    """Write a file only when read_only is False and path is permitted."""
    if read_only:
        raise PermissionError("Safety Policy: Write blocked in LEVEL 0 read-only mode.")
    ok, reason = policy.is_path_permitted(str(file_path))
    if not ok:
        raise PermissionError(f"Security Sandbox Breach: {reason}")
    p = pathlib.Path(file_path).resolve()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")
    return {"written": str(p), "bytes": len(content.encode("utf-8"))}


def execute_python_sandboxed(
    code: str,
    cwd: pathlib.Path,
    read_only: bool = True,
    timeout_sec: float = 10.0,
) -> Dict[str, Any]:
    """
    Execute a Python snippet in an isolated subprocess with timeout and output limits.
    In read_only mode, blocks destructive os/shutil/pathlib mutation patterns.
    """
    if read_only:
        blocked = [
            "os.remove", "os.unlink", "shutil", "subprocess", "socket",
            "urllib", "requests", "httpx", "__import__", "eval(", "exec(",
            "open(", ".write_text", ".write_bytes",
        ]
        for pat in blocked:
            if pat in code:
                return {
                    "success": False,
                    "stdout": "",
                    "stderr": f"Blocked in read-only mode: '{pat}' not permitted.",
                    "returncode": -1,
                }

    try:
        proc = subprocess.run(
            [sys.executable, "-I", "-c", code],
            cwd=str(cwd),
            capture_output=True,
            text=True,
            timeout=timeout_sec,
            env={"PATH": os.environ.get("PATH", ""), "PYTHONUTF8": "1"},
        )
        return {
            "success": proc.returncode == 0,
            "stdout": proc.stdout[:4000],
            "stderr": proc.stderr[:2000],
            "returncode": proc.returncode,
        }
    except subprocess.TimeoutExpired:
        return {
            "success": False,
            "stdout": "",
            "stderr": f"Execution timed out after {timeout_sec}s",
            "returncode": -2,
        }
