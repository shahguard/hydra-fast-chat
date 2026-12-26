#!/usr/bin/env python3
"""
HYDRA Strict Offline Mode Guard (`OFFLINE_ONLY`)
================================================
When OFFLINE_ONLY is enabled (via `OFFLINE_ONLY=true`, `HYDRA_MODE=offline`,
or an `OFFLINE_ONLY` marker file in the repository root):
  - Blocks ALL outbound network connections at the Python socket level
  - Permits ONLY loopback addresses (`127.0.0.1`, `::1`, `localhost`)
  - Disables cloud inference, external docs, remote telemetry, and auto-downloads.
"""

import ipaddress
import os
import pathlib
import socket
from typing import Any, Tuple

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent
OFFLINE_MARKER_FILE = PROJECT_ROOT / "OFFLINE_ONLY"

_ORIGINAL_CREATE_CONNECTION = socket.create_connection
_ORIGINAL_SOCKET_CONNECT = socket.socket.connect
_GUARD_INSTALLED = False


class OfflineModeViolationError(PermissionError):
    """Raised when outbound non-loopback network access is attempted in OFFLINE_ONLY mode."""


def is_offline_only() -> bool:
    if os.environ.get("OFFLINE_ONLY", "").lower() in ("1", "true", "yes"):
        return True
    if os.environ.get("HYDRA_MODE", "").lower() == "offline":
        return True
    if OFFLINE_MARKER_FILE.exists():
        return True
    return False


def is_loopback_host(host: Any) -> bool:
    if not host:
        return False
    h = str(host).strip().lower()
    if h in ("localhost", "127.0.0.1", "::1", "0.0.0.0"):
        return True
    try:
        return ipaddress.ip_address(h).is_loopback
    except ValueError:
        return False


def _guarded_create_connection(address: Tuple[Any, int], *args, **kwargs):
    if is_offline_only():
        host = address[0] if isinstance(address, tuple) and address else ""
        if not is_loopback_host(host):
            raise OfflineModeViolationError(
                f"OFFLINE_ONLY blocked outbound connection to '{host}'. Only localhost/127.0.0.1 is permitted."
            )
    return _ORIGINAL_CREATE_CONNECTION(address, *args, **kwargs)


def _guarded_socket_connect(self: socket.socket, address: Any):
    if is_offline_only() and self.family in (socket.AF_INET, socket.AF_INET6):
        host = address[0] if isinstance(address, tuple) and address else ""
        if host and not is_loopback_host(host):
            raise OfflineModeViolationError(
                f"OFFLINE_ONLY blocked socket connect to '{host}'. Only localhost/127.0.0.1 is permitted."
            )
    return _ORIGINAL_SOCKET_CONNECT(self, address)


def install_offline_network_guard() -> bool:
    """Install process-wide socket guard when OFFLINE_ONLY is active."""
    global _GUARD_INSTALLED
    if not _GUARD_INSTALLED:
        socket.create_connection = _guarded_create_connection  # type: ignore[assignment]
        socket.socket.connect = _guarded_socket_connect  # type: ignore[method-assign]
        _GUARD_INSTALLED = True
    return is_offline_only()
