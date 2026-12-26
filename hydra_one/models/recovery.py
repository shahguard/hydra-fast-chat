"""HYDRA ONE Recovery & Fallback Helpers (`hydra_one/models/recovery.py`)."""

from __future__ import annotations

from typing import Any, Dict

from hydra_one.models.loader import LlamaServerProcessManager
from hydra_one.models.registry import ModelEntry


def recover_to_primary(loader: LlamaServerProcessManager, primary_entry: ModelEntry, reason: str) -> Dict[str, Any]:
    """Ensure any failed/partial process is unloaded and restore the primary model."""
    unload_info = loader.unload()
    try:
        state = loader.load(primary_entry)
        return {
            "recovered": True,
            "reason": reason,
            "unload_info": unload_info,
            "restored_model": state.name,
            "pid": state.pid,
            "load_time_ms": state.load_time_ms,
            "ram_mb": state.ram_mb,
        }
    except Exception as exc:
        return {
            "recovered": False,
            "reason": f"{reason}; primary restore failed: {exc}",
            "unload_info": unload_info,
        }
