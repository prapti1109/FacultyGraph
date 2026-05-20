from typing import TypedDict

from agents.models import FacultyProfile


class CrawlState(TypedDict):
    # ── Run configuration ────────────────────────────────────────────────────
    target_country: str          # e.g. "India", "USA", "World"
    target_country_code: str     # e.g. "IN", "US", "WW"

    # ── Discovery phase output ───────────────────────────────────────────────
    seed_urls: list[str]         # Base URLs of discovered universities

    # ── Navigation phase output ──────────────────────────────────────────────
    current_url: str             # URL currently being processed
    discovered_links: list[str]  # All links found on a university homepage
    candidate_pages: list[str]   # LLM-ranked faculty-page candidates

    # ── Extraction phase output ──────────────────────────────────────────────
    extracted_profiles: list[FacultyProfile]

    # ── Run diagnostics ──────────────────────────────────────────────────────
    errors: list[str]
    pages_crawled: int
