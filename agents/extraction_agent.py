from __future__ import annotations

import json
import re
from typing import Any

from bs4 import BeautifulSoup
from ollama import AsyncClient

from agents.models import FacultyProfile
from config import settings
from utils.logger import get_logger
from utils.prompts import EXTRACTION_PROMPT

logger = get_logger(__name__)


class ExtractionAgent:
    """
    Extracts structured faculty profiles from raw HTML.

    Strategy:
    1. Rule-based extraction (fast, low cost) — regex for emails, names
    2. LLM extraction (high quality) — Ollama for semantic parsing
    Rule-based runs first; if it returns results, LLM is skipped to save tokens.
    """

    def __init__(self) -> None:
        self.client = AsyncClient(host=settings.ollama_host)

    async def _llm_extract(
        self, page_text: str, country: str = "global"
    ) -> list[FacultyProfile]:
        prompt = EXTRACTION_PROMPT.format(
            country=country,
            page_text=page_text[:15_000],
        )
        try:
            response = await self.client.chat(
                model=settings.ollama_extraction_model,
                messages=[{"role": "user", "content": prompt}],
            )
            content = response["message"]["content"]
            data = json.loads(self._extract_json_blob(content))
            profiles = []
            for row in data:
                if isinstance(row, dict):
                    try:
                        profiles.append(FacultyProfile(**{
                            k: v for k, v in row.items()
                            if k in FacultyProfile.__dataclass_fields__
                        }))
                    except Exception:
                        pass
            return profiles
        except Exception as exc:
            logger.debug("[ExtractionAgent] LLM extraction failed: %s", exc)
            return []

    @staticmethod
    def _extract_json_blob(text: str) -> str:
        """Pull the first JSON array out of LLM response text."""
        # Try to find a JSON array
        m = re.search(r"(\[.*?\])", text, flags=re.DOTALL)
        if m:
            return m.group(1)
        # Try to find a JSON object and wrap it
        m2 = re.search(r"(\{.*?\})", text, flags=re.DOTALL)
        if m2:
            return f"[{m2.group(1)}]"
        return "[]"

    def _rule_based_extract(self, html: str) -> list[FacultyProfile]:
        """
        Fast rule-based pass: extract emails and associate with nearby name text.
        Good for pages with simple faculty listings.
        """
        soup = BeautifulSoup(html, "html.parser")
        text = soup.get_text("\n", strip=True)
        emails = sorted(set(re.findall(
            r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,10}",
            text,
        )))
        out: list[FacultyProfile] = []
        for email in emails[:60]:
            # Derive a guess at a name from email local part
            local = email.split("@")[0]
            name_guess = re.sub(r"[._\-]", " ", local).title()
            out.append(FacultyProfile(name=name_guess, email=email))
        return out

    async def extract(
        self, html: str, country: str = "global"
    ) -> list[FacultyProfile]:
        """
        Extract faculty profiles from HTML.
        Tries rule-based first, then falls back to LLM.
        """
        fast = self._rule_based_extract(html)
        if fast:
            return fast
        page_text = BeautifulSoup(html, "html.parser").get_text("\n", strip=True)
        return await self._llm_extract(page_text, country=country)
