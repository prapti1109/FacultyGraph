"""
LangGraph orchestration workflow.
All DB calls are synchronous SQLite — no asyncpg, no PostgreSQL needed.
"""
from __future__ import annotations

from urllib.parse import urlparse

from langgraph.graph import END, StateGraph

from agents.discovery_agent import DiscoveryAgent
from agents.embedding_agent import EmbeddingAgent
from agents.extraction_agent import ExtractionAgent
from agents.navigation_agent import NavigationAgent
from agents.qualification_agent import QualificationAgent
from agents.validation_agent import ValidationAgent
from crawler.browser import fetch_rendered_html
from config import settings
from crawler.parser import extract_links, same_domain
from db.chroma import ChromaStore
from db.postgres import FacultyPayload, insert_faculty, upsert_university, log_crawl
from graph.state import CrawlState
from utils.logger import get_logger

logger = get_logger(__name__)


async def _fetch_safe(url: str) -> str | None:
    """Fetch URL with retries, returns None on failure."""
    for attempt in range(settings.crawl_page_retries + 1):
        try:
            return await fetch_rendered_html(url, timeout_ms=settings.crawl_page_timeout_s * 1000)
        except TimeoutError:
            if attempt == settings.crawl_page_retries:
                logger.warning("Timeout after retries: %s", url)
                return None
            logger.info("Retry %d for %s", attempt + 1, url)
        except Exception as exc:
            logger.warning("Fetch error %s: %s", url, exc)
            return None
    return None


# ─── Graph Nodes ────────────────────────────────────────────────────────────

async def discover_node(state: CrawlState) -> CrawlState:
    country = state.get("target_country") or settings.target_country
    logger.info("▶ DISCOVER  country=%s  mode=%s", country, settings.discovery_mode)

    agent = DiscoveryAgent(country=country)
    seed_urls = await agent.discover()
    state["seed_urls"] = seed_urls

    logger.info("✓ DISCOVER  found=%d university URLs", len(seed_urls))
    return state


async def navigate_node(state: CrawlState) -> CrawlState:
    nav = NavigationAgent()
    all_candidates: list[str] = []
    pages_crawled = 0

    for seed in state.get("seed_urls", []):
        logger.info("  NAVIGATE  seed=%s", seed)
        html = await _fetch_safe(seed)
        if not html:
            state["errors"].append(f"navigate: timeout {seed}")
            continue
        pages_crawled += 1
        links = extract_links(seed, html)
        links = [l for l in links if same_domain(seed, l)]
        picks = await nav.pick_candidate_pages(links, base_url=seed,
                                               top_k=settings.crawl_candidate_page_limit)
        logger.info("    ranked %d → picked %d candidate pages", len(links), len(picks))
        all_candidates.extend(picks)

    state["candidate_pages"] = list(dict.fromkeys(all_candidates))
    state["pages_crawled"] = pages_crawled
    logger.info("✓ NAVIGATE  candidate_pages=%d", len(state["candidate_pages"]))
    return state


async def extract_validate_store_node(state: CrawlState) -> CrawlState:
    country = state.get("target_country") or settings.target_country
    country_code = state.get("target_country_code") or settings.target_country_code

    extractor = ExtractionAgent()
    qualifier = QualificationAgent()
    validator = ValidationAgent()
    embedder = EmbeddingAgent()
    chroma = ChromaStore()

    profiles_stored: list = []
    seen: set[str] = set()
    pages_crawled = state.get("pages_crawled", 0)

    for page in state.get("candidate_pages", []):
        logger.info("  EXTRACT   page=%s", page)
        html = await _fetch_safe(page)
        if not html:
            state["errors"].append(f"extract: timeout {page}")
            log_crawl(urlparse(page).netloc, page, "timeout")
            continue
        pages_crawled += 1

        rows = await extractor.extract(html, country=country)
        domain = urlparse(page).netloc
        uni_id = upsert_university(domain=domain, name=domain,
                                   country=country, country_code=country_code)

        for r in rows:
            r.has_completed_phd = await qualifier.has_completed_phd(r.qualification)
            r.country = country
            r.confidence = validator.score(r, faculty_page_verified=True)
            key = validator.dedup_key(r, domain)
            if key in seen:
                continue
            seen.add(key)

            insert_faculty(FacultyPayload(
                university_id=uni_id,
                name=r.name or "Unknown",
                designation=r.designation,
                qualification=r.qualification,
                department=r.department,
                email=r.email,
                profile_url=r.profile_url or page,
                research_interests=r.research_interests,
                country=country,
                has_completed_phd=r.has_completed_phd,
                confidence=r.confidence,
                source_page=page,
            ))

            # Embed + store in ChromaDB
            try:
                vector_text = (
                    f"{r.name} {r.department} {r.qualification} "
                    f"{r.designation} {r.research_interests} {country}"
                ).strip()
                emb = embedder.embed(vector_text)
                chroma.upsert_profile(
                    doc_id=key, text=vector_text, embedding=emb,
                    metadata={
                        "name": r.name or "",
                        "email": r.email or "",
                        "department": r.department or "",
                        "qualification": r.qualification or "",
                        "designation": r.designation or "",
                        "source_page": page,
                        "domain": domain,
                        "country": country,
                        "country_code": country_code,
                        "has_phd": str(r.has_completed_phd),
                        "confidence": str(round(r.confidence, 3)),
                    },
                )
            except Exception as emb_err:
                logger.warning("Embedding failed for %s: %s", r.name, emb_err)

            profiles_stored.append(r)
            log_crawl(domain, page, "ok", message=f"extracted {r.name}")

        logger.info("    extracted %d profiles from %s", len(rows), page)

    state["extracted_profiles"] = profiles_stored
    state["pages_crawled"] = pages_crawled
    logger.info(
        "✓ EXTRACT   profiles=%d  phd=%d  errors=%d",
        len(profiles_stored),
        sum(1 for p in profiles_stored if p.has_completed_phd),
        len(state.get("errors", [])),
    )
    return state


# ─── Build Graph ─────────────────────────────────────────────────────────────

def build_workflow():
    graph = StateGraph(CrawlState)
    graph.add_node("discover", discover_node)
    graph.add_node("navigate", navigate_node)
    graph.add_node("extract_validate_store", extract_validate_store_node)
    graph.add_edge("discover", "navigate")
    graph.add_edge("navigate", "extract_validate_store")
    graph.add_edge("extract_validate_store", END)
    graph.set_entry_point("discover")
    return graph.compile()
