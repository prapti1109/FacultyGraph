"""
ScholarAgent — Global Faculty Intelligence System
Entry point. Runs without Docker, PostgreSQL, or Redis.
Requires: Python 3.11+, Ollama running locally.

Usage:
    python main.py --country India --mode seed --max-unis 5
    python main.py --country USA   --mode seed --max-unis 3
    python main.py --country World --mode seed --max-unis 10
"""
import argparse
import asyncio
import sys
from pathlib import Path

# Make sure data dirs exist before anything else imports config
Path("./data/chroma").mkdir(parents=True, exist_ok=True)
Path("./data").mkdir(parents=True, exist_ok=True)

from config import settings
from db.postgres import init_db, get_stats
from graph.workflow import build_workflow
from utils.logger import get_logger

logger = get_logger("main")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="ScholarAgent — Global Academic Talent Intelligence",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("--country", type=str, default="India",
        help="Target country. See data/country_tlds.json for supported values.")
    parser.add_argument("--mode", type=str, default="seed",
        choices=["seed", "search", "both"],
        help="seed = use known URLs | search = DuckDuckGo | both = combined")
    parser.add_argument("--max-unis", type=int, default=5,
        help="Max universities to crawl per run.")
    return parser.parse_args()


async def run_pipeline(country: str, mode: str, max_unis: int) -> dict:
    # Apply CLI overrides to settings
    settings.target_country = country
    settings.discovery_mode = mode
    settings.max_universities_per_run = max_unis

    print(f"\n{'='*60}")
    print(f"  ScholarAgent")
    print(f"  Country : {country}")
    print(f"  Mode    : {mode}")
    print(f"  Max Uni : {max_unis}")
    print(f"{'='*60}\n")

    # Init SQLite DB
    init_db()
    logger.info("SQLite DB initialised at %s", settings.db_path)

    workflow = build_workflow()
    initial_state = {
        "target_country": country,
        "target_country_code": settings.target_country_code,
        "seed_urls": [],
        "current_url": "",
        "discovered_links": [],
        "candidate_pages": [],
        "extracted_profiles": [],
        "errors": [],
        "pages_crawled": 0,
    }

    final_state = await workflow.ainvoke(initial_state)
    return final_state


def print_summary(final_state: dict) -> None:
    profiles = final_state.get("extracted_profiles", [])
    errors   = final_state.get("errors", [])
    pages    = final_state.get("pages_crawled", 0)
    phd      = [p for p in profiles if p.has_completed_phd]

    stats = get_stats()

    print(f"\n{'='*60}")
    print(f"  ✅  Run Complete")
    print(f"{'='*60}")
    print(f"  Pages crawled   : {pages}")
    print(f"  Profiles found  : {len(profiles)}")
    print(f"  PhD candidates  : {len(phd)}")
    print(f"  Errors          : {len(errors)}")
    print(f"{'='*60}")
    print(f"  📊 Cumulative DB totals:")
    print(f"     Universities  : {stats['total_universities']}")
    print(f"     Faculty total : {stats['total_faculty']}")
    print(f"     PhD total     : {stats['phd_candidates']}")
    print(f"  🌍 Countries indexed:")
    for c in stats["countries"]:
        print(f"     {c['country']}: {c['universities']} universities")
    print(f"{'='*60}")

    if profiles:
        print(f"\n  📋 Sample profiles extracted this run:\n")
        for p in profiles[:10]:
            phd_tag = "✅ PhD" if p.has_completed_phd else "❌ No PhD"
            print(f"  • {p.name:<30} | {p.designation:<25} | {phd_tag}")
            if p.department:
                print(f"    Dept: {p.department}")
            if p.email:
                print(f"    Email: {p.email}")
            print()

    if errors:
        print(f"\n  ⚠️  First 5 errors:")
        for e in errors[:5]:
            print(f"     {e}")

    print(f"\n  ▶ To start the dashboard:")
    print(f"     python -m streamlit run dashboard/streamlit_app.py --server.port 18501")
    print(f"  ▶ To start the API:")
    print(f"     python -m uvicorn api.server:app --host 127.0.0.1 --port 18000\n")


if __name__ == "__main__":
    args = parse_args()
    final_state = asyncio.run(
        run_pipeline(country=args.country, mode=args.mode, max_unis=args.max_unis)
    )
    print_summary(final_state)
