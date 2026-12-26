#!/usr/bin/env python3
"""
HYDRA V3.2 Context7 Live Documentation Client (Phase 6)
=======================================================
Optional external documentation retrieval via Upstash Context7 (MIT License).
Features:
  - Library resolution & versioned documentation lookup
  - Source provenance preservation (library_id, version, url, retrieved_at)
  - Graceful fallback when offline or Context7 is unavailable
  - No mandatory paid API key (optional CONTEXT7_API_KEY supported)
"""

import os
import time
import urllib.parse
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

import httpx


@dataclass
class DocRetrievalResult:
    success: bool
    library_name: str
    library_id: str = ""
    version: str = "latest"
    source_url: str = ""
    content: str = ""
    retrieved_at_utc: str = ""
    fallback_used: bool = False
    error: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "success": self.success,
            "library_name": self.library_name,
            "library_id": self.library_id,
            "version": self.version,
            "source_url": self.source_url,
            "content": self.content[:3000],
            "retrieved_at_utc": self.retrieved_at_utc,
            "fallback_used": self.fallback_used,
            "error": self.error,
        }


class Context7Client:
    """Optional Context7 HTTP/MCP documentation retriever with graceful fallback."""

    BASE_URL = "https://context7.com/api/v1"

    def _headers(self) -> Dict[str, str]:
        hdrs = {"User-Agent": "HYDRA-Docs/3.2"}
        key = os.environ.get("CONTEXT7_API_KEY", "")
        if key:
            hdrs["Authorization"] = f"Bearer {key}"
        return hdrs

    async def fetch_docs(self, library_name: str, topic: str = "", timeout: float = 10.0) -> DocRetrievalResult:
        ts = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        from core.offline_guard import is_offline_only
        if is_offline_only():
            return DocRetrievalResult(
                success=False,
                library_name=library_name,
                retrieved_at_utc=ts,
                fallback_used=True,
                error="Offline mode active; Context7 skipped gracefully.",
            )

        try:
            async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
                search_url = f"{self.BASE_URL}/search?query={urllib.parse.quote(library_name)}"
                sr = await client.get(search_url, headers=self._headers())
                if sr.status_code != 200:
                    return DocRetrievalResult(
                        success=False,
                        library_name=library_name,
                        retrieved_at_utc=ts,
                        fallback_used=True,
                        error=f"Context7 search HTTP {sr.status_code}; falling back gracefully.",
                    )
                results = sr.json().get("results", [])
                if not results:
                    return DocRetrievalResult(
                        success=False,
                        library_name=library_name,
                        retrieved_at_utc=ts,
                        fallback_used=True,
                        error=f"No Context7 library found for '{library_name}'.",
                    )
                lib_id = results[0].get("id") or results[0].get("settings", {}).get("project", "")
                version = results[0].get("version", "latest")
                doc_url = f"{self.BASE_URL}/{lib_id.lstrip('/')}?topic={urllib.parse.quote(topic)}&tokens=2000"
                dr = await client.get(doc_url, headers=self._headers())
                if dr.status_code != 200:
                    return DocRetrievalResult(
                        success=False,
                        library_name=library_name,
                        library_id=lib_id,
                        version=version,
                        retrieved_at_utc=ts,
                        fallback_used=True,
                        error=f"Context7 docs HTTP {dr.status_code}.",
                    )
                return DocRetrievalResult(
                    success=True,
                    library_name=library_name,
                    library_id=lib_id,
                    version=version,
                    source_url=doc_url,
                    content=dr.text[:4000],
                    retrieved_at_utc=ts,
                )
        except Exception as err:
            return DocRetrievalResult(
                success=False,
                library_name=library_name,
                retrieved_at_utc=ts,
                fallback_used=True,
                error=f"Context7 unavailable: {err}",
            )


context7_client = Context7Client()
