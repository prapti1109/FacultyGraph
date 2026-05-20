"""
ScholarAgent — All-in-One Demo Script
======================================
Run this single file to execute the complete system:
  1. Installs missing dependencies via pip
  2. Initialises SQLite database
  3. Crawls 2 Indian university pages
  4. Extracts faculty profiles with Ollama
  5. Stores in SQLite + ChromaDB
  6. Prints rich results table
  7. Launches the Streamlit dashboard

HOW TO RUN (copy-paste in any terminal):
    cd C:\\Users\\Administrator\\Desktop\\FacultyGraph
    python demo.py

Requirements: Python 3.10+, Ollama running on localhost:11434
"""
import subprocess
import sys
import os

# ── 0. Auto-install missing packages ─────────────────────────────────────────
REQUIRED = [
    "httpx", "beautifulsoup4", "chromadb",
    "langchain", "langgraph", "langchain-community",
    "ollama", "pydantic", "pydantic-settings",
    "email-validator", "fastapi", "uvicorn",
    "streamlit", "pandas", "orjson", "tenacity",
]

print("\n" + "="*60)
print("  ScholarAgent — Dependency Check")
print("="*60)
for pkg in REQUIRED:
    try:
        __import__(pkg.replace("-", "_").split("[")[0])
        print(f"  ✓ {pkg}")
    except ImportError:
        print(f"  Installing {pkg}...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", pkg, "-q"])
        print(f"  ✓ {pkg} installed")

print("\n  All dependencies ready.\n")

# ── 1. Setup ──────────────────────────────────────────────────────────────────
os.makedirs("./data/chroma", exist_ok=True)

import asyncio
import json
import re
import sqlite3
from pathlib import Path
from urllib.parse import urlparse, urljoin

import httpx
from bs4 import BeautifulSoup

# ── 2. Minimal inline config ──────────────────────────────────────────────────
OLLAMA_HOST          = "http://localhost:11434"
REASONING_MODEL      = "llama3.1:8b"
EXTRACTION_MODEL     = "qwen2.5:7b"
EMBED_MODEL          = "nomic-embed-text"
DB_PATH              = "./data/scholar_agent.db"
CHROMA_DIR           = "./data/chroma"
COUNTRY              = "India"
COUNTRY_CODE         = "IN"
TIMEOUT_S            = 25
PAGE_LIMIT_PER_UNI   = 4

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    )
}

SEEDS = [
    {"name": "IIT Madras",   "url": "https://www.iitm.ac.in"},
    {"name": "BITS Pilani",  "url": "https://www.bits-pilani.ac.in"},
]

# ── 3. SQLite helpers ────────────────────────────────────────────────────────
def db_init():
    Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS universities (
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT,
            domain TEXT UNIQUE, country TEXT, country_code TEXT, discovered_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS faculty (
            id INTEGER PRIMARY KEY AUTOINCREMENT, university_id INTEGER,
            name TEXT NOT NULL, designation TEXT, qualification TEXT,
            department TEXT, email TEXT UNIQUE, profile_url TEXT,
            country TEXT, has_completed_phd INTEGER DEFAULT 0,
            confidence REAL DEFAULT 0.0, source_page TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    """)
    conn.commit()
    conn.close()
    print("  ✓ SQLite database ready:", DB_PATH)

def db_upsert_university(domain, name, country, code):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    row = conn.execute("SELECT id FROM universities WHERE domain=?", (domain,)).fetchone()
    if row:
        conn.close()
        return row["id"]
    conn.execute("INSERT INTO universities (domain,name,country,country_code) VALUES (?,?,?,?)",
                 (domain, name, country, code))
    conn.commit()
    uid = conn.execute("SELECT id FROM universities WHERE domain=?", (domain,)).fetchone()["id"]
    conn.close()
    return uid

def db_insert_faculty(uni_id, name, designation, qualification, dept, email,
                      profile_url, country, has_phd, confidence, source_page):
    if not name or name.strip().lower() in ("", "unknown"):
        return
    conn = sqlite3.connect(DB_PATH)
    try:
        conn.execute(
            """INSERT OR IGNORE INTO faculty
               (university_id,name,designation,qualification,department,email,
                profile_url,country,has_completed_phd,confidence,source_page)
               VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
            (uni_id, name, designation, qualification, dept, email or None,
             profile_url, country, int(has_phd), round(confidence, 3), source_page)
        )
        conn.commit()
    finally:
        conn.close()

def db_stats():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    unis  = conn.execute("SELECT COUNT(*) FROM universities").fetchone()[0]
    fac   = conn.execute("SELECT COUNT(*) FROM faculty").fetchone()[0]
    phd   = conn.execute("SELECT COUNT(*) FROM faculty WHERE has_completed_phd=1").fetchone()[0]
    rows  = conn.execute("SELECT * FROM faculty ORDER BY confidence DESC LIMIT 20").fetchall()
    conn.close()
    return unis, fac, phd, [dict(r) for r in rows]

# ── 4. HTTP fetch ─────────────────────────────────────────────────────────────
async def fetch(url: str) -> str | None:
    try:
        async with httpx.AsyncClient(headers=HEADERS, timeout=TIMEOUT_S,
                                     follow_redirects=True, verify=False) as c:
            r = await c.get(url)
            if r.status_code < 400:
                return r.text
    except Exception as e:
        print(f"    ✗ fetch failed {url}: {e}")
    return None

# ── 5. Link extraction & ranking ──────────────────────────────────────────────
def extract_links(base_url: str, html: str) -> list[str]:
    soup = BeautifulSoup(html, "html.parser")
    links = set()
    for a in soup.find_all("a", href=True):
        u = urljoin(base_url, a["href"]).split("#")[0]
        if u.startswith("http") and urlparse(u).netloc == urlparse(base_url).netloc:
            links.add(u)
    return sorted(links)

FACULTY_HINTS = re.compile(
    r"(faculty|people|staff|department|academics|professor|team|members|directory)",
    re.IGNORECASE
)

def rank_links(links: list[str], top_k: int = 5) -> list[str]:
    scored = [(sum(1 for _ in FACULTY_HINTS.finditer(u)), u) for u in links]
    scored.sort(reverse=True)
    return [u for s, u in scored if s > 0][:top_k]

# ── 6. Ollama helpers ─────────────────────────────────────────────────────────
def ollama_chat(model: str, prompt: str) -> str:
    try:
        import ollama as _ol
        r = _ol.Client(host=OLLAMA_HOST).chat(
            model=model,
            messages=[{"role": "user", "content": prompt}]
        )
        return r["message"]["content"]
    except Exception as e:
        return f"ERROR:{e}"

def ollama_embed(text: str) -> list[float]:
    import ollama as _ol
    r = _ol.Client(host=OLLAMA_HOST).embeddings(model=EMBED_MODEL, prompt=text)
    return r["embedding"]

def ollama_available() -> bool:
    try:
        import ollama as _ol
        _ol.Client(host=OLLAMA_HOST).list()
        return True
    except Exception:
        return False

# ── 7. Faculty extraction ─────────────────────────────────────────────────────
EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,10}")
INST_TLDS = {".edu", ".ac.in", ".edu.in", ".ac.uk", ".edu.au", ".ac.jp", ".edu.sg"}

def rule_based_extract(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    text = soup.get_text("\n", strip=True)
    emails = list(set(EMAIL_RE.findall(text)))[:40]
    out = []
    for e in emails:
        local = e.split("@")[0]
        name  = re.sub(r"[._\-]", " ", local).title()
        out.append({"name": name, "email": e, "designation": "", "qualification": "",
                    "department": "", "profile_url": ""})
    return out

EXTRACT_PROMPT = """Extract ALL faculty member profiles from this university page.
Return ONLY a JSON array. Each item must have:
name, designation, qualification, email, department, profile_url
Use "" for missing fields. Include only faculty (not students/admin).

PAGE TEXT:
{text}"""

def llm_extract(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    text = soup.get_text("\n", strip=True)[:12000]
    prompt = EXTRACT_PROMPT.format(text=text)
    raw = ollama_chat(EXTRACTION_MODEL, prompt)
    m = re.search(r"\[.*\]", raw, re.DOTALL)
    if not m:
        return []
    try:
        data = json.loads(m.group(0))
        return [d for d in data if isinstance(d, dict)]
    except Exception:
        return []

PHD_PROMPT = """Does this qualification indicate a COMPLETED PhD? Answer YES or NO only.
Qualification: {q}"""
PURSUING = re.compile(r"\b(pursuing|ongoing|in progress|enrolled)\b", re.IGNORECASE)
PHD_RE   = re.compile(r"\b(phd|ph\.d|dphil|doctor of philosophy)\b", re.IGNORECASE)

def has_phd(qual: str, use_llm: bool = True) -> bool:
    if not qual:
        return False
    if PURSUING.search(qual):
        return False
    if PHD_RE.search(qual):
        return True
    if use_llm:
        ans = ollama_chat(REASONING_MODEL, PHD_PROMPT.format(q=qual))
        return ans.strip().upper().startswith("YES")
    return False

def confidence_score(profile: dict, faculty_page: bool = True) -> float:
    s = 0.0
    email = profile.get("email", "")
    if email and any(email.lower().endswith(t) for t in INST_TLDS):
        s += 0.30
    if email and "@" in email:
        s += 0.10
    if profile.get("qualification"):
        s += 0.25
    if faculty_page:
        s += 0.15
    if profile.get("designation") and re.search(
        r"(professor|lecturer|faculty|researcher|associate|assistant)", 
        profile["designation"], re.I
    ):
        s += 0.10
    if profile.get("department"):
        s += 0.05
    if not profile.get("name") or profile["name"].strip().lower() == "unknown":
        s -= 0.15
    return round(max(0.0, min(1.0, s)), 3)

# ── 8. ChromaDB ───────────────────────────────────────────────────────────────
def get_chroma():
    try:
        import chromadb
        client = chromadb.PersistentClient(path=CHROMA_DIR)
        return client.get_or_create_collection("faculty_profiles")
    except Exception:
        return None

def chroma_upsert(col, doc_id, text, embedding, metadata):
    if col is None:
        return
    try:
        col.upsert(ids=[doc_id], documents=[text],
                   embeddings=[embedding], metadatas=[metadata])
    except Exception:
        pass

def chroma_search(col, query_emb, n=10):
    if col is None:
        return []
    try:
        r = col.query(query_embeddings=[query_emb], n_results=n,
                      include=["documents","metadatas","distances"])
        results = []
        for doc, meta, dist in zip(r["documents"][0], r["metadatas"][0], r["distances"][0]):
            results.append({"text": doc, "distance": round(dist,4), **meta})
        return results
    except Exception:
        return []

# ── 9. Main pipeline ──────────────────────────────────────────────────────────
async def pipeline():
    print("\n" + "="*60)
    print("  ScholarAgent — Pipeline Starting")
    print(f"  Country : {COUNTRY}  |  Seeds: {len(SEEDS)}")
    print("="*60)

    db_init()
    chroma_col = get_chroma()
    use_llm = ollama_available()
    print(f"\n  Ollama  : {'✓ Connected (' + REASONING_MODEL + ')' if use_llm else '✗ Not running — using rule-based only'}")
    print()

    all_profiles = []
    seen_keys = set()

    for seed in SEEDS:
        uni_name = seed["name"]
        uni_url  = seed["url"]
        domain   = urlparse(uni_url).netloc
        print(f"\n  🏛  {uni_name}  ({uni_url})")

        uni_id = db_upsert_university(domain, uni_name, COUNTRY, COUNTRY_CODE)

        # Fetch homepage
        print(f"    → Fetching homepage...")
        html = await fetch(uni_url)
        if not html:
            print(f"    ✗ Could not reach {uni_url}")
            continue

        # Get candidate faculty pages
        links = extract_links(uni_url, html)
        candidates = rank_links(links, top_k=PAGE_LIMIT_PER_UNI)
        # Also add the homepage itself as a candidate
        candidates = [uni_url] + candidates
        print(f"    → Found {len(links)} links → picked {len(candidates)} candidate pages")

        uni_profiles = []
        for page_url in candidates:
            print(f"    → Extracting: {page_url[:80]}...")
            page_html = await fetch(page_url)
            if not page_html:
                continue

            # Try LLM extraction, fall back to rule-based
            if use_llm:
                profiles = llm_extract(page_html)
                if not profiles:
                    profiles = rule_based_extract(page_html)
            else:
                profiles = rule_based_extract(page_html)

            print(f"       Found {len(profiles)} profiles on this page")

            for p in profiles:
                # Dedup key
                raw_key = f"{p.get('email','').lower()}|{p.get('name','').lower()}|{domain}"
                import hashlib
                key = hashlib.sha256(raw_key.encode()).hexdigest()
                if key in seen_keys:
                    continue
                seen_keys.add(key)

                # PhD classification
                p["has_phd"] = has_phd(p.get("qualification",""), use_llm=use_llm)
                p["confidence"] = confidence_score(p, faculty_page=True)
                p["source_page"] = page_url
                p["domain"] = domain
                p["university"] = uni_name

                # Save to SQLite
                db_insert_faculty(
                    uni_id=uni_id,
                    name=p.get("name",""),
                    designation=p.get("designation",""),
                    qualification=p.get("qualification",""),
                    dept=p.get("department",""),
                    email=p.get("email",""),
                    profile_url=p.get("profile_url","") or page_url,
                    country=COUNTRY,
                    has_phd=p["has_phd"],
                    confidence=p["confidence"],
                    source_page=page_url,
                )

                # Embed + store in ChromaDB
                if use_llm:
                    try:
                        vec_text = (f"{p.get('name','')} {p.get('department','')} "
                                    f"{p.get('qualification','')} {p.get('designation','')} {COUNTRY}")
                        emb = ollama_embed(vec_text)
                        chroma_upsert(chroma_col, key, vec_text, emb, {
                            "name": p.get("name",""), "email": p.get("email",""),
                            "department": p.get("department",""),
                            "qualification": p.get("qualification",""),
                            "designation": p.get("designation",""),
                            "country": COUNTRY, "country_code": COUNTRY_CODE,
                            "has_phd": str(p["has_phd"]),
                            "confidence": str(p["confidence"]),
                            "source_page": page_url,
                        })
                    except Exception:
                        pass

                uni_profiles.append(p)

        print(f"    ✓ {uni_name}: {len(uni_profiles)} unique profiles extracted")
        all_profiles.extend(uni_profiles)

    return all_profiles

# ── 10. Print summary ─────────────────────────────────────────────────────────
def print_summary(profiles: list[dict]):
    unis, fac_total, phd_total, top_rows = db_stats()
    phd_this_run = sum(1 for p in profiles if p.get("has_phd"))

    print("\n" + "="*60)
    print("  ✅  ScholarAgent Run Complete!")
    print("="*60)
    print(f"  Profiles this run : {len(profiles)}")
    print(f"  PhD (this run)    : {phd_this_run}")
    print(f"  DB — Universities : {unis}")
    print(f"  DB — Faculty total: {fac_total}")
    print(f"  DB — PhD total    : {phd_total}")
    print("="*60)

    if top_rows:
        print(f"\n  📋 Top Profiles by Confidence:\n")
        print(f"  {'Name':<28} {'PhD':<6} {'Conf':<6} {'Email':<35}")
        print(f"  {'-'*28} {'-'*6} {'-'*6} {'-'*35}")
        for r in top_rows[:15]:
            phd_mark = "✅" if r.get("has_completed_phd") else "❌"
            name     = (r.get("name") or "—")[:27]
            conf     = f"{r.get('confidence', 0):.2f}"
            email    = (r.get("email") or "—")[:34]
            print(f"  {name:<28} {phd_mark:<6} {conf:<6} {email:<35}")
    else:
        print("\n  No profiles stored yet.")

# ── 11. Launch dashboard ──────────────────────────────────────────────────────
def launch_dashboard():
    print("\n" + "="*60)
    print("  🚀 Launching Streamlit Dashboard...")
    print("  URL: http://localhost:18501")
    print("="*60 + "\n")
    subprocess.Popen(
        [sys.executable, "-m", "streamlit", "run",
         "dashboard/streamlit_app.py",
         "--server.port", "18501",
         "--server.headless", "true"],
        cwd=os.path.dirname(os.path.abspath(__file__))
    )
    import time, webbrowser
    time.sleep(4)
    webbrowser.open("http://localhost:18501")

# ── ENTRY POINT ───────────────────────────────────────────────────────────────
if __name__ == "__main__":
    import warnings
    warnings.filterwarnings("ignore")

    profiles = asyncio.run(pipeline())
    print_summary(profiles)
    launch_dashboard()
