"""
HTTP fetcher using httpx — no Playwright, no browser needed.
Falls back gracefully on timeout/errors.
"""
from __future__ import annotations

import httpx

from config import settings
from utils.logger import get_logger

logger = get_logger(__name__)

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
}


async def fetch_rendered_html(url: str, timeout_ms: int = 20000) -> str:
    """
    Fetch a URL using httpx (async, no browser required).
    timeout_ms is converted to seconds for httpx.
    """
    timeout_s = timeout_ms / 1000
    try:
        async with httpx.AsyncClient(
            headers=HEADERS,
            timeout=timeout_s,
            follow_redirects=True,
            verify=False,          # Skip SSL verification for university sites with bad certs
        ) as client:
            resp = await client.get(url)
            resp.raise_for_status()
            return resp.text
    except httpx.TimeoutException:
        raise TimeoutError(f"Timeout fetching {url}")
    except Exception as exc:
        logger.debug("fetch_rendered_html error for %s: %s", url, exc)
        raise
