"""HYDRA APEX Web Discovery Engine (Section 5.4).

Discovers and deduplicates canonical URLs strictly within SourceRegistry
boundaries up to `source.max_depth`. External unapproved domains are rejected.
"""

from __future__ import annotations

from collections import deque
from typing import Dict, List, Set, Tuple

from sources.content_fetcher import AcquiredItem, ContentFetcher
from sources.source_registry import SourceRegistry, SourceSecurityError


class WebDiscoveryEngine:
    """Bounded, policy-enforced link discovery over approved sources."""

    def __init__(self, registry: SourceRegistry, fetcher: ContentFetcher) -> None:
        self.registry = registry
        self.fetcher = fetcher

    def discover(self, source_id: str, seed_url: str, *, max_pages: int = 20) -> List[AcquiredItem]:
        src = self.registry.validate_url_for_source(source_id, seed_url)
        max_depth = src.max_depth if src.discovery_enabled else 0
        queue: deque[Tuple[str, int]] = deque([(seed_url, 0)])
        visited: Set[str] = set()
        acquired: List[AcquiredItem] = []

        while queue and len(acquired) < max_pages:
            url, depth = queue.popleft()
            norm = url.split("#")[0].rstrip("/") or url
            if norm in visited:
                continue
            visited.add(norm)
            try:
                item = self.fetcher.fetch(source_id, url)
            except (SourceSecurityError, Exception):
                continue

            acquired.append(item)
            canon_norm = item.canonical_url.split("#")[0].rstrip("/") or item.canonical_url
            visited.add(canon_norm)

            if depth < max_depth:
                for link in item.links:
                    ln_norm = link.split("#")[0].rstrip("/") or link
                    if ln_norm in visited:
                        continue
                    try:
                        self.registry.validate_url_for_source(source_id, link)
                        queue.append((link, depth + 1))
                    except SourceSecurityError:
                        # External or disallowed link — skip without crawling
                        continue
        return acquired
