"""HYDRA APEX Source Registry & SSRF/Boundary Guard (Section 5.3).

Enforces:
  - Source states: APPROVED, PAUSED, REVOKED
  - HTTP / HTTPS schemes only
  - Rejection of private, loopback, link-local, multicast, and reserved IPs
  - DNS resolution validation (anti-SSRF / anti-DNS-rebinding)
  - Domain and path prefix allowlists
  - Per-domain rate limiting
"""

from __future__ import annotations

import ipaddress
import json
import socket
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

from memory.apex_db import ApexDatabase

VALID_SOURCE_STATES = {"APPROVED", "PAUSED", "REVOKED"}


class SourceSecurityError(PermissionError):
    """Raised when a URL violates source boundary, scheme, or SSRF policy."""


@dataclass
class ResearchSource:
    source_id: str
    name: str
    base_url: str
    allowed_domains: List[str]
    allowed_paths: List[str] = field(default_factory=lambda: ["/"])
    discovery_enabled: bool = True
    max_depth: int = 2
    read_only: bool = True
    status: str = "APPROVED"


class SourceRegistry:
    """Registry and security gatekeeper for approved research sources."""

    def __init__(
        self,
        db: Optional[ApexDatabase] = None,
        *,
        min_domain_interval_sec: float = 0.25,
        allow_loopback_for_testing: bool = False,
    ) -> None:
        self.db = db or ApexDatabase()
        self.min_domain_interval_sec = min_domain_interval_sec
        self.allow_loopback_for_testing = allow_loopback_for_testing
        self._last_request_by_domain: Dict[str, float] = {}

    def register_source(self, source: ResearchSource) -> ResearchSource:
        if source.status not in VALID_SOURCE_STATES:
            raise ValueError(f"Invalid source status: {source.status}")
        parsed = urlparse(source.base_url)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise SourceSecurityError(f"Invalid base_url scheme or host: {source.base_url}")
        self.validate_network_host(parsed.hostname)
        now = time.time()
        with self.db.connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO research_sources(
                    id, name, base_url, allowed_domains_json, allowed_paths_json,
                    discovery_enabled, max_depth, status, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    source.source_id,
                    source.name,
                    source.base_url,
                    json.dumps([d.lower() for d in source.allowed_domains]),
                    json.dumps(source.allowed_paths or ["/"]),
                    1 if source.discovery_enabled else 0,
                    int(source.max_depth),
                    source.status,
                    now,
                ),
            )
        return source

    def set_status(self, source_id: str, status: str) -> None:
        if status not in VALID_SOURCE_STATES:
            raise ValueError(f"Invalid source status: {status}")
        with self.db.connect() as conn:
            cur = conn.execute("UPDATE research_sources SET status = ? WHERE id = ?", (status, source_id))
            if cur.rowcount == 0:
                raise KeyError(f"Source {source_id} not found")

    def get_source(self, source_id: str) -> Optional[ResearchSource]:
        with self.db.connect() as conn:
            row = conn.execute("SELECT * FROM research_sources WHERE id = ?", (source_id,)).fetchone()
            if not row:
                return None
            return ResearchSource(
                source_id=row["id"],
                name=row["name"],
                base_url=row["base_url"],
                allowed_domains=json.loads(row["allowed_domains_json"]),
                allowed_paths=json.loads(row["allowed_paths_json"]),
                discovery_enabled=bool(row["discovery_enabled"]),
                max_depth=int(row["max_depth"]),
                status=row["status"],
            )

    def list_sources(self, status: Optional[str] = None) -> List[ResearchSource]:
        with self.db.connect() as conn:
            if status:
                rows = conn.execute("SELECT * FROM research_sources WHERE status = ?", (status,)).fetchall()
            else:
                rows = conn.execute("SELECT * FROM research_sources").fetchall()
            return [
                ResearchSource(
                    source_id=r["id"],
                    name=r["name"],
                    base_url=r["base_url"],
                    allowed_domains=json.loads(r["allowed_domains_json"]),
                    allowed_paths=json.loads(r["allowed_paths_json"]),
                    discovery_enabled=bool(r["discovery_enabled"]),
                    max_depth=int(r["max_depth"]),
                    status=r["status"],
                )
                for r in rows
            ]

    def validate_network_host(self, hostname: str) -> str:
        """Resolve hostname and reject private/loopback/link-local/reserved IPs."""
        host = hostname.strip().lower()
        if not host:
            raise SourceSecurityError("Empty hostname")
        # Direct IP literal check
        try:
            ip_obj = ipaddress.ip_address(host)
            self._check_ip_allowed(ip_obj, host)
            return str(ip_obj)
        except ValueError:
            pass

        try:
            infos = socket.getaddrinfo(host, None)
        except socket.gaierror as exc:
            raise SourceSecurityError(f"DNS resolution failed for {host}: {exc}") from exc

        resolved_ips: List[str] = []
        for _, _, _, _, sockaddr in infos:
            ip_str = sockaddr[0]
            ip_obj = ipaddress.ip_address(ip_str)
            self._check_ip_allowed(ip_obj, host)
            resolved_ips.append(ip_str)
        if not resolved_ips:
            raise SourceSecurityError(f"No IP addresses resolved for {host}")
        return resolved_ips[0]

    def _check_ip_allowed(self, ip_obj: ipaddress.IPv4Address | ipaddress.IPv6Address, host: str) -> None:
        if ip_obj.is_loopback and self.allow_loopback_for_testing:
            return
        if (
            ip_obj.is_private
            or ip_obj.is_loopback
            or ip_obj.is_link_local
            or ip_obj.is_multicast
            or ip_obj.is_reserved
            or ip_obj.is_unspecified
        ):
            raise SourceSecurityError(f"Blocked non-public IP destination {ip_obj} for host {host}")

    def validate_url_for_source(self, source_id: str, url: str) -> ResearchSource:
        src = self.get_source(source_id)
        if src is None:
            raise SourceSecurityError(f"Unknown source_id: {source_id}")
        if src.status != "APPROVED":
            raise SourceSecurityError(f"Source {source_id} is {src.status}, not APPROVED")

        parsed = urlparse(url)
        if parsed.scheme not in {"http", "https"}:
            raise SourceSecurityError(f"Unsupported scheme '{parsed.scheme}'; HTTP/HTTPS only")
        host = (parsed.hostname or "").lower()
        if not host:
            raise SourceSecurityError(f"Missing hostname in URL: {url}")

        if not any(host == d.lower() or host.endswith("." + d.lower()) for d in src.allowed_domains):
            raise SourceSecurityError(f"Domain '{host}' is outside allowed_domains for {source_id}")

        path = parsed.path or "/"
        if src.allowed_paths and not any(path.startswith(prefix) for prefix in src.allowed_paths):
            raise SourceSecurityError(f"Path '{path}' is outside allowed_paths for {source_id}")

        self.validate_network_host(host)
        return src

    def wait_rate_limit(self, url: str) -> None:
        host = (urlparse(url).hostname or "").lower()
        now = time.monotonic()
        last = self._last_request_by_domain.get(host, 0.0)
        delta = now - last
        if delta < self.min_domain_interval_sec:
            time.sleep(self.min_domain_interval_sec - delta)
        self._last_request_by_domain[host] = time.monotonic()
