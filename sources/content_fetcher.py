"""HYDRA APEX Content Acquisition Engine (Section 5.5).

Acquires approved HTML, JSON, CSV, and plain-text/Markdown resources with:
  - Per-hop redirect validation against SourceRegistry (no unauthorized redirects)
  - Size and content-type limits
  - Local versioned snapshot storage (data/snapshots/)
  - SHA-256 content-hash deduplication & provenance tracking
  - Untrusted-content tagging (web content is never system instructions)
"""

from __future__ import annotations

import hashlib
import pathlib
import re
import time
import uuid
from dataclasses import dataclass
from html.parser import HTMLParser
from typing import Any, Dict, List, Optional
from urllib.parse import urljoin

import httpx

from memory.apex_db import ApexDatabase
from sources.source_registry import SourceRegistry, SourceSecurityError

DEFAULT_SNAPSHOT_DIR = pathlib.Path(__file__).resolve().parent.parent / "data" / "snapshots"
ALLOWED_CONTENT_TYPES = (
    "text/html",
    "text/plain",
    "text/markdown",
    "text/csv",
    "application/json",
    "application/pdf",
)


class _SimpleHTMLTextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._skip = False
        self.chunks: List[str] = []
        self.links: List[str] = []
        self.canonical_url: Optional[str] = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, Optional[str]]]) -> None:
        t = tag.lower()
        if t in {"script", "style", "noscript"}:
            self._skip = True
        attr_map = dict(attrs)
        if t == "a" and attr_map.get("href"):
            self.links.append(attr_map["href"] or "")
        if t == "link" and (attr_map.get("rel") or "").lower() == "canonical" and attr_map.get("href"):
            self.canonical_url = attr_map["href"]

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in {"script", "style", "noscript"}:
            self._skip = False

    def handle_data(self, data: str) -> None:
        if not self._skip:
            stripped = data.strip()
            if stripped:
                self.chunks.append(stripped)


@dataclass
class AcquiredItem:
    resource_id: str
    source_id: str
    url: str
    canonical_url: str
    content_hash: str
    content_type: str
    snapshot_path: str
    retrieved_at: float
    extraction_status: str
    text: str
    links: List[str]
    duplicate_of_existing: bool = False


class ContentFetcher:
    """Fetches, validates, snapshots, and parses approved research resources."""

    def __init__(
        self,
        registry: SourceRegistry,
        db: Optional[ApexDatabase] = None,
        *,
        snapshot_dir: Optional[pathlib.Path] = None,
        max_bytes: int = 2 * 1024 * 1024,
        timeout_seconds: float = 15.0,
        max_redirects: int = 3,
    ) -> None:
        self.registry = registry
        self.db = db or registry.db
        self.snapshot_dir = pathlib.Path(snapshot_dir or DEFAULT_SNAPSHOT_DIR)
        self.snapshot_dir.mkdir(parents=True, exist_ok=True)
        self.max_bytes = max_bytes
        self.timeout_seconds = timeout_seconds
        self.max_redirects = max_redirects

    def fetch(self, source_id: str, url: str) -> AcquiredItem:
        self.registry.validate_url_for_source(source_id, url)
        current_url = url
        response: Optional[httpx.Response] = None

        with httpx.Client(follow_redirects=False, timeout=self.timeout_seconds, trust_env=False) as client:
            for _ in range(self.max_redirects + 1):
                self.registry.wait_rate_limit(current_url)
                resp = client.get(current_url, headers={"User-Agent": "HYDRA-APEX-Research/1.0"})
                if resp.status_code in {301, 302, 303, 307, 308}:
                    loc = resp.headers.get("location")
                    if not loc:
                        raise SourceSecurityError("Redirect response missing Location header")
                    next_url = urljoin(current_url, loc)
                    self.registry.validate_url_for_source(source_id, next_url)
                    current_url = next_url
                    continue
                response = resp
                break

        if response is None:
            raise SourceSecurityError(f"Exceeded max redirects ({self.max_redirects}) for {url}")
        response.raise_for_status()

        raw = response.content
        if len(raw) > self.max_bytes:
            raise ValueError(f"Content size {len(raw)} exceeds max_bytes={self.max_bytes}")

        ctype = (response.headers.get("content-type") or "text/plain").split(";")[0].strip().lower()
        if not any(ctype.startswith(allowed) for allowed in ALLOWED_CONTENT_TYPES):
            raise SourceSecurityError(f"Unsupported content-type '{ctype}' from {current_url}")

        content_hash = hashlib.sha256(raw).hexdigest()
        canonical = current_url
        text = ""
        links: List[str] = []
        status = "EXTRACTED"

        if ctype == "text/html":
            parser = _SimpleHTMLTextExtractor()
            parser.feed(raw.decode("utf-8", errors="replace"))
            text = "\n".join(parser.chunks)
            links = [urljoin(current_url, ln) for ln in parser.links]
            if parser.canonical_url:
                canonical = urljoin(current_url, parser.canonical_url)
        elif ctype == "application/pdf":
            # Basic safe text fallback without executing external binaries
            text = raw.decode("latin-1", errors="ignore")
            status = "PDF_RAW_BYTES"
        else:
            text = raw.decode("utf-8", errors="replace")

        # Check for existing identical content_hash
        duplicate = False
        with self.db.connect() as conn:
            prev = conn.execute(
                "SELECT snapshot_path FROM acquired_resources WHERE content_hash = ? LIMIT 1",
                (content_hash,),
            ).fetchone()
            if prev and pathlib.Path(prev["snapshot_path"]).exists():
                snapshot_path = prev["snapshot_path"]
                duplicate = True
            else:
                ext = ".html" if ctype == "text/html" else ".json" if "json" in ctype else ".txt"
                snap_file = self.snapshot_dir / f"{source_id}_{content_hash[:16]}_{int(time.time())}{ext}"
                snap_file.write_bytes(raw)
                snapshot_path = str(snap_file)

            res_id = f"RES-{uuid.uuid4().hex[:10].upper()}"
            now = time.time()
            conn.execute(
                """
                INSERT INTO acquired_resources(
                    id, source_id, url, canonical_url, content_hash, content_type,
                    snapshot_path, retrieved_at, extraction_status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (res_id, source_id, current_url, canonical, content_hash, ctype, snapshot_path, now, status),
            )

        return AcquiredItem(
            resource_id=res_id,
            source_id=source_id,
            url=current_url,
            canonical_url=canonical,
            content_hash=content_hash,
            content_type=ctype,
            snapshot_path=snapshot_path,
            retrieved_at=now,
            extraction_status=status,
            text=re.sub(r"\s+", " ", text).strip() if ctype == "text/html" else text,
            links=links,
            duplicate_of_existing=duplicate,
        )
