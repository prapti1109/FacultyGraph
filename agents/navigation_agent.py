from __future__ import annotations

import json
import re
from typing import Any

from ollama import AsyncClient

from config import settings
from utils.logger import get_logger
from utils.prompts import NAVIGATION_PROMPT

logger = get_logger(__name__)

_LINK_PATTERN = re.compile(r"https?://[^\s\"'>]+", re.IGNORECASE)


def _parse_ranked_links(llm_output: str, all_links: list[str]) -> list[str]:
    """
    Parse LLM output to extract an ordered list of URLs.
    Tries JSON first, then regex URL extraction, then index-list extraction.
    Falls back to a simple keyword heuristic if LLM fails.
    """
    # Strategy 1: JSON array of URLs
    try:
        data = json.loads(llm_output)
        if isinstance(data, list):
            return [u for u in data if isinstance(u, str) and u.startswith("http")]
    except Exception:
        pass

    # Strategy 2: regex pick URLs from response
    found = _LINK_PATTERN.findall(llm_output)
    valid = [u for u in found if u in all_links]
    if valid:
        return valid

    # Strategy 3: pick indices ("1. /faculty  2. /departments")
    indices = [int(m) - 1 for m in re.findall(r"\b(\d+)\b", llm_output)]
    picked = [all_links[i] for i in indices if 0 <= i < len(all_links)]
    if picked:
        return picked

    # Fallback: keyword heuristic (same as old behavior)
    return _keyword_rank(all_links)


def _keyword_rank(links: list[str]) -> list[str]:
    hints = ("faculty", "people", "department", "staff", "academics", "professors", "team")

    def score(link: str) -> int:
        low = link.lower()
        return sum(1 for k in hints if k in low)

    ranked = sorted(links, key=score, reverse=True)
    return [l for l in ranked if score(l) > 0]


class NavigationAgent:
    """
    Agentic navigation: given a list of links from a university homepage,
    uses an LLM to identify which URLs most likely contain faculty profiles.
    Falls back to keyword heuristic if Ollama is unavailable.
    """

    def __init__(self) -> None:
        self.client = AsyncClient(host=settings.ollama_host)

    async def pick_candidate_pages(
        self,
        links: list[str],
        base_url: str = "",
        top_k: int = 10,
    ) -> list[str]:
        if not links:
            return []

        # Truncate to avoid huge prompts
        link_sample = links[:80]
        link_list_str = "\n".join(f"{i+1}. {l}" for i, l in enumerate(link_sample))

        try:
            prompt = NAVIGATION_PROMPT.format(
                base_url=base_url,
                link_list=link_list_str,
            )
            response = await self.client.chat(
                model=settings.ollama_reasoning_model,
                messages=[{"role": "user", "content": prompt}],
            )
            content = response["message"]["content"]
            ranked = _parse_ranked_links(content, link_sample)
            logger.debug(
                "[NavigationAgent] LLM ranked %d candidates from %d links at %s",
                len(ranked),
                len(links),
                base_url,
            )
            return ranked[:top_k]

        except Exception as exc:
            logger.warning("[NavigationAgent] LLM navigation failed (%s), using heuristic.", exc)
            return _keyword_rank(links)[:top_k]
