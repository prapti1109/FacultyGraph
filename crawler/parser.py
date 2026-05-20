from __future__ import annotations

from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup


FACULTY_HINTS = ("faculty", "people", "department", "staff", "academics")


def extract_links(base_url: str, html: str) -> list[str]:
    soup = BeautifulSoup(html, "html.parser")
    out: set[str] = set()
    for a in soup.find_all("a", href=True):
        url = urljoin(base_url, a["href"]).split("#")[0]
        if url.startswith("http"):
            out.add(url)
    return sorted(out)


def rank_faculty_links(links: list[str]) -> list[str]:
    def score(link: str) -> int:
        low = link.lower()
        return sum(1 for k in FACULTY_HINTS if k in low)

    ranked = sorted(links, key=score, reverse=True)
    return [l for l in ranked if score(l) > 0]


def same_domain(seed: str, candidate: str) -> bool:
    return urlparse(seed).netloc == urlparse(candidate).netloc
