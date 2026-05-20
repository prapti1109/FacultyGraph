from __future__ import annotations

import re


def extract_text_from_pdf_bytes(pdf_bytes: bytes) -> str:
    # Placeholder implementation to keep project runnable without heavy PDF deps by default.
    text = pdf_bytes.decode("latin-1", errors="ignore")
    text = re.sub(r"\s+", " ", text)
    return text[:20000]
