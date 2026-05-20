"""
SQLite-backed persistence layer.
Uses standard sqlite3 (built into Python) — no PostgreSQL, no Docker needed.
"""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from config import settings

_DB_PATH = settings.db_path


def _get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(_DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """Create tables if they don't exist."""
    Path(_DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    conn = _get_conn()
    cur = conn.cursor()
    cur.executescript("""
        CREATE TABLE IF NOT EXISTS universities (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            university_name TEXT,
            domain          TEXT UNIQUE NOT NULL,
            country         TEXT,
            country_code    TEXT,
            state           TEXT,
            city            TEXT,
            tier            TEXT,
            website_url     TEXT,
            discovered_at   TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS faculty (
            id                INTEGER PRIMARY KEY AUTOINCREMENT,
            university_id     INTEGER REFERENCES universities(id),
            name              TEXT NOT NULL,
            designation       TEXT,
            qualification     TEXT,
            department        TEXT,
            email             TEXT UNIQUE,
            profile_url       TEXT,
            research_interests TEXT,
            country           TEXT,
            has_completed_phd INTEGER DEFAULT 0,
            confidence        REAL DEFAULT 0.0,
            source_page       TEXT,
            created_at        TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS crawl_logs (
            id                INTEGER PRIMARY KEY AUTOINCREMENT,
            university_domain TEXT,
            url               TEXT NOT NULL,
            status            TEXT NOT NULL,
            http_status       INTEGER,
            message           TEXT,
            crawl_time        TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS discovery_runs (
            id                  INTEGER PRIMARY KEY AUTOINCREMENT,
            target_country      TEXT NOT NULL,
            target_country_code TEXT,
            discovery_mode      TEXT,
            universities_found  INTEGER DEFAULT 0,
            pages_crawled       INTEGER DEFAULT 0,
            profiles_extracted  INTEGER DEFAULT 0,
            phd_candidates      INTEGER DEFAULT 0,
            started_at          TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            finished_at         TIMESTAMP
        );
    """)
    conn.commit()
    conn.close()


def upsert_university(
    domain: str,
    name: str = "",
    country: str = "",
    country_code: str = "",
    state: str = "",
    city: str = "",
    tier: str = "",
    website_url: str = "",
) -> int:
    conn = _get_conn()
    cur = conn.cursor()
    cur.execute("SELECT id, country FROM universities WHERE domain = ?", (domain,))
    row = cur.fetchone()
    if row:
        uni_id = row["id"]
        if country and not row["country"]:
            cur.execute(
                "UPDATE universities SET country=?, country_code=? WHERE id=?",
                (country, country_code, uni_id),
            )
            conn.commit()
        conn.close()
        return uni_id

    cur.execute(
        """INSERT INTO universities
           (domain, university_name, country, country_code, state, city, tier, website_url)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (domain, name or domain, country, country_code, state, city, tier,
         website_url or f"https://{domain}"),
    )
    conn.commit()
    uni_id = cur.lastrowid
    conn.close()
    return uni_id


@dataclass
class FacultyPayload:
    university_id: int
    name: str
    designation: str = ""
    qualification: str = ""
    department: str = ""
    email: str = ""
    profile_url: str = ""
    research_interests: str = ""
    country: str = ""
    has_completed_phd: bool = False
    confidence: float = 0.0
    source_page: str = ""


def insert_faculty(payload: FacultyPayload) -> None:
    if not payload.name:
        return
    conn = _get_conn()
    cur = conn.cursor()
    try:
        cur.execute(
            """INSERT OR IGNORE INTO faculty
               (university_id, name, designation, qualification, department, email,
                profile_url, research_interests, country, has_completed_phd, confidence, source_page)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                payload.university_id, payload.name, payload.designation,
                payload.qualification, payload.department, payload.email or None,
                payload.profile_url, payload.research_interests, payload.country,
                int(payload.has_completed_phd), payload.confidence, payload.source_page,
            ),
        )
        conn.commit()
    except Exception:
        pass
    finally:
        conn.close()


def log_crawl(domain: str, url: str, status: str, http_status: int = 0, message: str = "") -> None:
    conn = _get_conn()
    conn.execute(
        "INSERT INTO crawl_logs (university_domain, url, status, http_status, message) VALUES (?,?,?,?,?)",
        (domain, url, status, http_status, message),
    )
    conn.commit()
    conn.close()


def get_stats() -> dict:
    conn = _get_conn()
    total_unis = conn.execute("SELECT COUNT(*) FROM universities").fetchone()[0]
    total_faculty = conn.execute("SELECT COUNT(*) FROM faculty").fetchone()[0]
    total_phd = conn.execute("SELECT COUNT(*) FROM faculty WHERE has_completed_phd=1").fetchone()[0]
    rows = conn.execute(
        "SELECT country, COUNT(*) as cnt FROM universities WHERE country IS NOT NULL GROUP BY country ORDER BY cnt DESC"
    ).fetchall()
    conn.close()
    return {
        "total_universities": total_unis,
        "total_faculty": total_faculty,
        "phd_candidates": total_phd,
        "countries": [{"country": r["country"], "universities": r["cnt"]} for r in rows],
    }


def search_faculty(query_lower: str, country: str = "", has_phd: Optional[bool] = None,
                   department: str = "", limit: int = 20) -> list[dict]:
    """Simple keyword search over faculty table for dashboard/API use."""
    conn = _get_conn()
    clauses = ["(LOWER(name) LIKE ? OR LOWER(qualification) LIKE ? OR LOWER(department) LIKE ? OR LOWER(designation) LIKE ?)"]
    like = f"%{query_lower}%"
    params: list = [like, like, like, like]

    if country:
        clauses.append("country = ?")
        params.append(country)
    if has_phd is True:
        clauses.append("has_completed_phd = 1")
    elif has_phd is False:
        clauses.append("has_completed_phd = 0")
    if department:
        clauses.append("LOWER(department) LIKE ?")
        params.append(f"%{department.lower()}%")

    sql = f"SELECT * FROM faculty WHERE {' AND '.join(clauses)} LIMIT ?"
    params.append(limit)
    rows = conn.execute(sql, params).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_all_faculty(limit: int = 200) -> list[dict]:
    conn = _get_conn()
    rows = conn.execute("SELECT * FROM faculty ORDER BY confidence DESC LIMIT ?", (limit,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]
