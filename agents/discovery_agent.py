"""
Discovery Agent — finds university base URLs for any target country.
Uses seed_universities.json + optional DuckDuckGo search.
All HTTP checks are done with httpx (sync) — no Playwright needed.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from urllib.parse import urlparse

import httpx

from config import settings
from db.postgres import upsert_university
from utils.logger import get_logger

logger = get_logger(__name__)

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    )
}


def _load_country_config(country: str) -> dict:
    path = Path(settings.country_tlds_path)
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    return data.get(country, data.get("World", {}))


def _load_seeds(country: str) -> list[dict]:
    path = Path(settings.seed_universities_path)
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    return data.get(country, [])


def _normalize_url(url: str) -> str:
    url = url.strip().rstrip("/")
    if not url.startswith("http"):
        url = "https://" + url
    return url


def _matches_tld(domain: str, tlds: list[str]) -> bool:
    domain_lower = domain.lower()
    return any(domain_lower.endswith(tld) for tld in tlds)


def _looks_like_university(domain: str) -> bool:
    edu = re.compile(
        r"(univ|college|institute|iit|nit|iiit|bits|edu|ac\.|"
        r"university|polytechnic|academy|school|faculty)",
        re.IGNORECASE,
    )
    bad = re.compile(
        r"(wikipedia|youtube|facebook|linkedin|twitter|google|bing|amazon|reddit)",
        re.IGNORECASE,
    )
    return bool(edu.search(domain)) and not bool(bad.search(domain))


def _is_reachable(url: str, timeout: int = 10) -> bool:
    """Synchronous reachability check."""
    try:
        with httpx.Client(headers=HEADERS, timeout=timeout,
                          follow_redirects=True, verify=False) as client:
            resp = client.get(url)
            return resp.status_code < 500
    except Exception:
        return False


class DiscoveryAgent:
    def __init__(self, country: str | None = None) -> None:
        self.country = country or settings.target_country
        self.country_code = settings.target_country_code
        self.mode = settings.discovery_mode
        self.max_unis = settings.max_universities_per_run
        self._cfg = _load_country_config(self.country)
        self._tlds: list[str] = self._cfg.get("tlds", [])
        self._queries: list[str] = self._cfg.get("search_queries", [])

    async def discover(self) -> list[str]:
        """Return list of reachable university base URLs."""
        domains: dict[str, str] = {}  # domain → full url

        if self.mode in ("seed", "both"):
            for entry in _load_seeds(self.country):
                url = _normalize_url(entry.get("url", ""))
                if not url:
                    continue
                d = urlparse(url).netloc
                if d:
                    domains[d] = url
            logger.info("[Discovery] seed entries=%d for %s", len(domains), self.country)

        if self.mode in ("search", "both"):
            search_urls = self._search_duckduckgo()
            for url in search_urls:
                d = urlparse(url).netloc
                if d and d not in domains:
                    domains[d] = url
            logger.info("[Discovery] after search total=%d", len(domains))

        # Cap and verify reachability
        verified: list[str] = []
        for domain, url in list(domains.items())[: self.max_unis]:
            logger.info("  Checking reachability: %s", url)
            if _is_reachable(url):
                upsert_university(
                    domain=domain, name=domain,
                    country=self.country, country_code=self.country_code,
                    website_url=url,
                )
                verified.append(url)
                logger.info("  ✓ Reachable: %s", url)
            else:
                logger.warning("  ✗ Unreachable: %s", url)

        return verified

    def _search_duckduckgo(self) -> list[str]:
        try:
            from duckduckgo_search import DDGS
        except ImportError:
            logger.warning("duckduckgo-search not installed. pip install duckduckgo-search")
            return []
        found: list[str] = []
        seen: set[str] = set()
        with DDGS() as ddgs:
            for q in self._queries[:3]:
                try:
                    for r in ddgs.text(q, max_results=20):
                        url = r.get("href") or r.get("url", "")
                        if not url.startswith("http"):
                            continue
                        d = urlparse(url).netloc
                        if not d or d in seen:
                            continue
                        if self._tlds and not _matches_tld(d, self._tlds):
                            continue
                        if not _looks_like_university(d):
                            continue
                        seen.add(d)
                        found.append(f"{urlparse(url).scheme}://{d}")
                except Exception as exc:
                    logger.warning("DuckDuckGo query failed: %s", exc)
        return found
