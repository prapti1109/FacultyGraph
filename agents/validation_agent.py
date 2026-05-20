from __future__ import annotations

import hashlib
import re

from agents.models import FacultyProfile
from utils.validators import is_valid_email

# Institutional email TLDs across major countries / regions
# Used to award confidence points regardless of target country
INSTITUTIONAL_TLDS: set[str] = {
    ".edu",       # USA, many international
    ".ac.in",     # India
    ".edu.in",    # India (alternative)
    ".ac.uk",     # United Kingdom
    ".edu.au",    # Australia
    ".ac.jp",     # Japan
    ".edu.sg",    # Singapore
    ".edu.cn",    # China
    ".ac.za",     # South Africa
    ".edu.my",    # Malaysia
    ".ac.nz",     # New Zealand
    ".edu.ng",    # Nigeria
    ".edu.gh",    # Ghana
    ".ac.ke",     # Kenya
    ".edu.pk",    # Pakistan
    ".edu.bd",    # Bangladesh
    ".edu.np",    # Nepal
    ".ca",        # Canada (universities use .ca)
    ".de",        # Germany
}

DESIGNATION_FACULTY_HINTS = re.compile(
    r"(professor|lecturer|faculty|associate|assistant|researcher|"
    r"scientist|fellow|instructor|dean|chair|head)",
    re.IGNORECASE,
)


class ValidationAgent:
    """
    Validates and scores faculty profiles.

    Confidence scoring is country-agnostic: uses a global set of
    institutional TLDs and designation keywords.
    """

    def dedup_key(self, p: FacultyProfile, university_domain: str) -> str:
        """SHA-256 key for deduplication across name + email + domain."""
        raw = f"{(p.email or '').strip().lower()}|{(p.name or '').strip().lower()}|{university_domain.lower()}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def has_institutional_email(self, email: str) -> bool:
        """Return True if the email domain matches a known institutional TLD."""
        if not email or "@" not in email:
            return False
        domain = email.split("@", 1)[1].lower()
        return any(domain.endswith(tld) for tld in INSTITUTIONAL_TLDS)

    def looks_like_faculty(self, designation: str) -> bool:
        """Return True if designation text suggests a faculty role."""
        return bool(DESIGNATION_FACULTY_HINTS.search(designation or ""))

    def score(
        self,
        p: FacultyProfile,
        faculty_page_verified: bool = True,
    ) -> float:
        """
        Compute a confidence score [0.0, 1.0] for the profile.

        Scoring rubric:
          +0.30  institutional email (any country)
          +0.10  valid email syntax
          +0.25  qualification present
          +0.15  faculty page was verified
          +0.10  designation looks like faculty
          +0.05  department present
          +0.05  profile_url present
          -0.15  no name found
        """
        s = 0.0
        if self.has_institutional_email(p.email or ""):
            s += 0.30
        if is_valid_email(p.email or ""):
            s += 0.10
        if p.qualification:
            s += 0.25
        if faculty_page_verified:
            s += 0.15
        if self.looks_like_faculty(p.designation or ""):
            s += 0.10
        if p.department:
            s += 0.05
        if p.profile_url:
            s += 0.05
        if not p.name or p.name.strip().lower() in ("", "unknown"):
            s -= 0.15

        return round(max(0.0, min(1.0, s)), 4)
