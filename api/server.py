"""
ScholarAgent FastAPI server.
Uses SQLite + ChromaDB — no PostgreSQL, no Docker needed.
"""
from __future__ import annotations

from typing import Optional
import asyncio

from fastapi import FastAPI
from pydantic import BaseModel

from db.postgres import get_stats, search_faculty, get_all_faculty
from db.chroma import ChromaStore
from agents.embedding_agent import EmbeddingAgent
from utils.logger import get_logger

logger = get_logger(__name__)

app = FastAPI(
    title="ScholarAgent API",
    version="0.2.0",
    description="Global academic faculty intelligence — semantic search over profiles worldwide.",
)

_embedder: Optional[EmbeddingAgent] = None
_store: Optional[ChromaStore] = None


def _get_embedder() -> EmbeddingAgent:
    global _embedder
    if _embedder is None:
        _embedder = EmbeddingAgent()
    return _embedder


def _get_store() -> ChromaStore:
    global _store
    if _store is None:
        _store = ChromaStore()
    return _store


class SearchRequest(BaseModel):
    query: str
    top_k: int = 10
    country: Optional[str] = None
    has_phd: Optional[bool] = None
    department: Optional[str] = None
    min_confidence: float = 0.0


class RunRequest(BaseModel):
    country: str = "India"
    mode: str = "seed"
    max_unis: int = 5


@app.get("/health")
async def health():
    return {"status": "ok", "version": "0.2.0"}


@app.get("/stats")
async def stats():
    try:
        return get_stats()
    except Exception as exc:
        return {"error": str(exc)}


@app.get("/countries")
async def countries():
    data = get_stats()
    return {"countries": data.get("countries", [])}


@app.post("/search")
async def search(req: SearchRequest):
    """
    Search faculty profiles.
    Uses ChromaDB semantic search + SQLite keyword fallback.
    """
    results = []

    # Try semantic search first (requires Ollama embedding model)
    try:
        emb = _get_embedder().embed(req.query)
        where = {}
        if req.country:
            where["country"] = req.country
        if req.has_phd is not None:
            where["has_phd"] = str(req.has_phd)

        chroma_res = _get_store().search(
            emb,
            n_results=req.top_k,
            where=where if where else None,
        )
        results = chroma_res.get("results", [])
    except Exception as exc:
        logger.warning("Semantic search failed (%s), falling back to keyword search.", exc)
        # Keyword fallback from SQLite
        rows = search_faculty(
            req.query.lower(),
            country=req.country or "",
            has_phd=req.has_phd,
            department=req.department or "",
            limit=req.top_k,
        )
        results = rows

    # Apply department filter if provided (post-filter)
    if req.department:
        dept_lower = req.department.lower()
        results = [r for r in results if dept_lower in str(r.get("department", "")).lower()
                   or dept_lower in str(r.get("text", "")).lower()]

    # Apply min confidence filter
    if req.min_confidence > 0:
        results = [r for r in results
                   if float(r.get("confidence", 0)) >= req.min_confidence]

    return {"results": results[:req.top_k], "count": len(results[:req.top_k])}


@app.get("/faculty")
async def all_faculty(limit: int = 50):
    """Return all stored faculty profiles."""
    return {"results": get_all_faculty(limit=limit)}


@app.post("/run")
async def trigger_run(req: RunRequest):
    """Trigger a background crawl run."""
    from config import settings as cfg
    cfg.target_country = req.country
    cfg.discovery_mode = req.mode
    cfg.max_universities_per_run = req.max_unis

    async def _bg():
        from db.postgres import init_db
        from graph.workflow import build_workflow
        init_db()
        wf = build_workflow()
        state = {
            "target_country": req.country,
            "target_country_code": "",
            "seed_urls": [], "current_url": "",
            "discovered_links": [], "candidate_pages": [],
            "extracted_profiles": [], "errors": [], "pages_crawled": 0,
        }
        result = await wf.ainvoke(state)
        logger.info("Background run complete: %d profiles", len(result.get("extracted_profiles", [])))

    asyncio.create_task(_bg())
    return {"status": "started", "country": req.country, "mode": req.mode}
