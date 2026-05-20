from __future__ import annotations

import re

from ollama import AsyncClient

from config import settings
from utils.logger import get_logger
from utils.prompts import PHD_CLASSIFICATION_PROMPT

logger = get_logger(__name__)

# Fast heuristic patterns — avoids LLM call for obvious cases
_PURSUING_PATTERN = re.compile(r"\b(pursuing|ongoing|in progress|enrolled|doing)\b", re.IGNORECASE)
_PHD_PATTERN = re.compile(r"\b(phd|ph\.d|dphil|doctor of philosophy)\b", re.IGNORECASE)


class QualificationAgent:
    """
    Determines whether a faculty member has a completed PhD.

    Uses fast regex heuristics first, then falls back to LLM reasoning
    only for ambiguous cases.
    """

    def __init__(self) -> None:
        self.client = AsyncClient(host=settings.ollama_host)

    async def has_completed_phd(self, qualification: str) -> bool:
        q = (qualification or "").strip()
        if not q:
            return False

        # Fast path: obviously pursuing
        if _PURSUING_PATTERN.search(q):
            return False

        # Fast path: has PhD keyword with no pursuit indicators
        if _PHD_PATTERN.search(q):
            return True

        # Ambiguous — ask LLM
        prompt = PHD_CLASSIFICATION_PROMPT.format(qualification=q)
        try:
            response = await self.client.chat(
                model=settings.ollama_reasoning_model,
                messages=[{"role": "user", "content": prompt}],
            )
            answer = response["message"]["content"].strip().upper()
            return answer.startswith("YES")
        except Exception as exc:
            logger.debug("[QualificationAgent] LLM call failed: %s", exc)
            return False
