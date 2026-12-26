#!/usr/bin/env python3
"""
HYDRA V3.2 Source-Grounded Research Intelligence Subsystem (Phase 3)
====================================================================
Supports:
  - Live Academic Paper Retrieval (OpenAlex API & arXiv Atom API)
  - Local Technical Documentation Retrieval (workspace-sandboxed)
  - Source version, publication dates, and strict citation provenance
  - Conflicting-source detection
  - Reproducible research reports distinguishing:
      * verified_facts
      * interpretations
      * hypotheses
      * unknowns

Rule: NEVER invent references or citations.
"""

import os
import pathlib
import time
import urllib.parse
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

import httpx

from core.mcp_runtime import McpSecurityPolicy


@dataclass
class SourceRecord:
    source_id: str
    title: str
    source_type: str  # openalex | arxiv | technical_doc
    url: str
    publication_date: str
    version: str = ""
    authors: List[str] = field(default_factory=list)
    abstract: str = ""
    retrieved_at_utc: str = field(default_factory=lambda: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.source_id,
            "title": self.title,
            "source_type": self.source_type,
            "url": self.url,
            "publication_date": self.publication_date,
            "version": self.version,
            "authors": self.authors,
            "abstract": self.abstract[:600],
            "retrieved_at_utc": self.retrieved_at_utc,
        }


def _reconstruct_openalex_abstract(inv_idx: Optional[Dict[str, List[int]]]) -> str:
    if not inv_idx or not isinstance(inv_idx, dict):
        return ""
    pos_word: Dict[int, str] = {}
    for word, positions in inv_idx.items():
        for pos in positions:
            pos_word[pos] = word
    return " ".join(pos_word[k] for k in sorted(pos_word.keys()))[:800]


class ResearchEngine:
    """Retrieves real primary/academic/technical sources without fabricating citations."""

    async def search_openalex(self, query: str, limit: int = 3, timeout: float = 12.0) -> List[SourceRecord]:
        from core.offline_guard import is_offline_only
        if is_offline_only():
            return []
        url = f"https://api.openalex.org/works?search={urllib.parse.quote(query)}&per-page={limit}"
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                r = await client.get(url, headers={"User-Agent": "HYDRA-Research/3.2 (mailto:research@hydra.local)"})
                if r.status_code != 200:
                    return []
                results = r.json().get("results", [])
        except Exception:
            return []

        records: List[SourceRecord] = []
        for w in results[:limit]:
            doi = w.get("doi") or w.get("id") or ""
            authors = [a.get("author", {}).get("display_name", "") for a in w.get("authorships", [])[:4]]
            records.append(
                SourceRecord(
                    source_id=str(w.get("id", "")).split("/")[-1],
                    title=w.get("title") or "Untitled",
                    source_type="openalex",
                    url=doi,
                    publication_date=str(w.get("publication_date") or w.get("publication_year") or "unknown"),
                    version=str(w.get("type") or "article"),
                    authors=[a for a in authors if a],
                    abstract=_reconstruct_openalex_abstract(w.get("abstract_inverted_index")),
                )
            )
        return records

    async def search_arxiv(self, query: str, limit: int = 3, timeout: float = 12.0) -> List[SourceRecord]:
        from core.offline_guard import is_offline_only
        if is_offline_only():
            return []
        url = f"https://export.arxiv.org/api/query?search_query=all:{urllib.parse.quote(query)}&start=0&max_results={limit}"
        try:
            async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
                r = await client.get(url)
                if r.status_code != 200:
                    return []
                root = ET.fromstring(r.text)
        except Exception:
            return []

        ns = {"atom": "http://www.w3.org/2005/Atom"}
        records: List[SourceRecord] = []
        for entry in root.findall("atom:entry", ns)[:limit]:
            eid = (entry.findtext("atom:id", "", ns) or "").strip()
            title = " ".join((entry.findtext("atom:title", "", ns) or "").split())
            summary = " ".join((entry.findtext("atom:summary", "", ns) or "").split())
            pub = (entry.findtext("atom:published", "", ns) or "")[:10]
            authors = [a.findtext("atom:name", "", ns) or "" for a in entry.findall("atom:author", ns)[:4]]
            records.append(
                SourceRecord(
                    source_id=eid.split("/")[-1],
                    title=title,
                    source_type="arxiv",
                    url=eid,
                    publication_date=pub or "unknown",
                    version="preprint",
                    authors=[a for a in authors if a],
                    abstract=summary[:800],
                )
            )
        return records

    def search_local_docs(self, query: str, workspace_root: pathlib.Path, limit: int = 3) -> List[SourceRecord]:
        import re
        pol = McpSecurityPolicy(allowed_roots=[workspace_root])
        q_low = query.lower()
        q_terms = [t for t in re.findall(r"[a-z0-9]{3,}", q_low) if t not in {"what", "does", "the", "and", "for", "with", "that", "this", "from", "about", "say"}]
        scored_matches: List[tuple] = []

        for fp in workspace_root.glob("*.md"):
            ok, _ = pol.is_path_permitted(str(fp))
            if not ok:
                continue
            text = fp.read_text(encoding="utf-8", errors="replace")
            fname_low = fp.name.lower()

            # Explicit filename boost (e.g. HYDRA_OFFLINE_SETUP.md)
            score = 100 if fname_low in q_low else 0
            score += sum(2 for t in q_terms if t in fname_low)

            # Chunk into sections/paragraphs and score each passage
            chunks = [c.strip() for c in re.split(r"\n(?=#)|\n\n+", text) if c.strip()]
            scored_chunks = []
            for ch in chunks:
                ch_low = ch.lower()
                c_score = sum(1 for t in q_terms if t in ch_low)
                if c_score > 0:
                    scored_chunks.append((c_score, ch))
            scored_chunks.sort(key=lambda x: x[0], reverse=True)

            if scored_chunks:
                score += sum(c[0] for c in scored_chunks[:3])
                best_excerpts = "\n...\n".join(c[1][:500] for c in scored_chunks[:3])
            elif score >= 100:
                best_excerpts = text[:1200]
            else:
                continue

            scored_matches.append((
                score,
                SourceRecord(
                    source_id=fp.name,
                    title=fp.name,
                    source_type="technical_doc",
                    url=f"workspace://{fp.name}",
                    publication_date=time.strftime("%Y-%m-%d", time.gmtime(fp.stat().st_mtime)),
                    version="local",
                    abstract=best_excerpts[:1400],
                ),
            ))

        scored_matches.sort(key=lambda x: x[0], reverse=True)
        return [m[1] for m in scored_matches[:limit]]

    async def compile_research_report(
        self,
        query: str,
        workspace_root: Optional[pathlib.Path] = None,
        include_online: bool = True,
    ) -> Dict[str, Any]:
        sources: List[SourceRecord] = []
        if workspace_root is not None:
            sources.extend(self.search_local_docs(query, workspace_root, limit=2))
        if include_online and os.environ.get("HYDRA_MODE", "").lower() != "offline":
            oa = await self.search_openalex(query, limit=2)
            ax = await self.search_arxiv(query, limit=2)
            sources.extend(oa)
            sources.extend(ax)

        # Detect potential version/date conflicts across sources
        conflicts: List[str] = []
        years = sorted({s.publication_date[:4] for s in sources if s.publication_date[:4].isdigit()})
        if len(years) > 1:
            conflicts.append(f"Sources span multiple publication years ({years[0]}–{years[-1]}); verify latest state.")

        verified_facts = [
            f"[{s.source_id}] ({s.publication_date}, {s.source_type}): {s.title} — {s.url}"
            for s in sources
        ]
        unknowns = [] if sources else ["No primary or local sources retrieved for this query; cannot verify factual claims."]

        return {
            "query": query,
            "sources_count": len(sources),
            "sources": [s.to_dict() for s in sources],
            "verified_facts": verified_facts,
            "interpretations": ["Synthesis must be grounded strictly in the listed SourceRecords."],
            "hypotheses": [],
            "unknowns": unknowns,
            "conflicts": conflicts,
            "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        }


research_engine = ResearchEngine()
