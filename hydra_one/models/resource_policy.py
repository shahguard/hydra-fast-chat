"""HYDRA ONE Resource Policy & Real Windows RAM Monitoring (`hydra_one/models/resource_policy.py`)."""

from __future__ import annotations

import ctypes
import subprocess
from dataclasses import dataclass
from typing import Any, Dict


class _MEMORYSTATUSEX(ctypes.Structure):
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


def get_system_memory() -> Dict[str, float]:
    """Read real Windows physical memory via GlobalMemoryStatusEx."""
    stat = _MEMORYSTATUSEX()
    stat.dwLength = ctypes.sizeof(_MEMORYSTATUSEX)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat))
    total_gb = round(stat.ullTotalPhys / (1024 ** 3), 3)
    avail_gb = round(stat.ullAvailPhys / (1024 ** 3), 3)
    used_gb = round(total_gb - avail_gb, 3)
    return {
        "total_gb": total_gb,
        "avail_gb": avail_gb,
        "used_gb": used_gb,
        "load_pct": float(stat.dwMemoryLoad),
    }


def get_process_ram_mb(pid: int) -> float:
    """Measure process WorkingSet64 in MB via PowerShell/Windows."""
    try:
        out = subprocess.check_output(
            ["powershell", "-NoProfile", "-Command", f"(Get-Process -Id {int(pid)}).WorkingSet64"],
            text=True,
            timeout=3.0,
        ).strip()
        return round(int(out) / (1024 * 1024), 2)
    except Exception:
        return 0.0


@dataclass
class MemoryBudgetCheck:
    allowed: bool
    mode: str
    available_ram_gb: float
    required_ram_gb: float
    memory_pressure: bool
    reason: str


class ResourcePolicy:
    """Enforces sequential vs dual residency based on measured available RAM."""

    def __init__(self, dual_residency_enabled: bool = False, reserve_ram_gb: float = 1.0) -> None:
        self.dual_residency_enabled = dual_residency_enabled
        self.reserve_ram_gb = float(reserve_ram_gb)

    def may_load_specialist(
        self,
        available_ram_gb: float,
        primary_memory_gb: float,
        specialist_memory_gb: float,
    ) -> bool:
        if not self.dual_residency_enabled:
            return False
        required = primary_memory_gb + specialist_memory_gb + self.reserve_ram_gb
        return available_ram_gb >= required

    def choose_mode(self, available_ram_gb: float, primary_memory_gb: float, specialist_memory_gb: float) -> str:
        if self.may_load_specialist(available_ram_gb, primary_memory_gb, specialist_memory_gb):
            return "DUAL_RESIDENT_IF_SAFE"
        return "SEQUENTIAL_SWITCH"

    def check_single_model_budget(self, model_ram_gb: float) -> MemoryBudgetCheck:
        mem = get_system_memory()
        avail = mem["avail_gb"]
        req = round(model_ram_gb + self.reserve_ram_gb, 3)
        pressure = mem["load_pct"] >= 92.0 or avail < 0.6
        ok = (not pressure) and (avail >= min(req, model_ram_gb * 0.6))
        reason = (
            f"avail={avail}GB, est_model={model_ram_gb}GB, reserve={self.reserve_ram_gb}GB, load={mem['load_pct']}%"
        )
        return MemoryBudgetCheck(
            allowed=ok,
            mode="SEQUENTIAL_SWITCH" if not self.dual_residency_enabled else "DUAL_RESIDENT_IF_SAFE",
            available_ram_gb=avail,
            required_ram_gb=req,
            memory_pressure=pressure,
            reason=reason,
        )
