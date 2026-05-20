"""
ScholarAgent Streamlit Dashboard.
Reads directly from SQLite + ChromaDB — no API server needed for basic operation.
"""
import json
from pathlib import Path

import streamlit as st

# Page config
st.set_page_config(
    page_title="ScholarAgent — Global Faculty Intelligence",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Imports (graceful fallback if API server is offline) ─────────────────────
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from config import settings
from db.postgres import get_stats, search_faculty, get_all_faculty, init_db

# Ensure DB exists
init_db()

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.image("https://img.icons8.com/fluency/96/graduation-cap.png", width=64)
    st.title("ScholarAgent")
    st.caption("🌍 Global Academic Intelligence")
    st.divider()

    # Country list from data file
    _tld_path = Path(settings.country_tlds_path)
    _countries = ["All"]
    if _tld_path.exists():
        _tld_data = json.loads(_tld_path.read_text(encoding="utf-8"))
        _countries += list(_tld_data.keys())

    selected_country = st.selectbox("🌍 Filter by Country", _countries)
    st.divider()

    st.subheader("🚀 Start New Crawl")
    crawl_country = st.selectbox("Country to crawl",
        [c for c in _countries if c != "All"],
        index=[c for c in _countries if c != "All"].index("India")
        if "India" in _countries else 0)
    crawl_mode = st.selectbox("Mode", ["seed", "search", "both"])
    max_unis = st.slider("Max universities", 1, 20, 3)

    if st.button("▶ Run Crawl", type="primary", use_container_width=True):
        import subprocess, sys
        cmd = [sys.executable, "main.py",
               "--country", crawl_country,
               "--mode", crawl_mode,
               "--max-unis", str(max_unis)]
        st.session_state["crawl_running"] = True
        proc = subprocess.Popen(cmd, cwd=os.path.dirname(os.path.dirname(__file__)),
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        output = []
        with st.spinner(f"Crawling {crawl_country}..."):
            for line in proc.stdout:
                output.append(line.rstrip())
        st.success("Crawl complete! Refresh the page to see updated stats.")
        with st.expander("Crawl log"):
            st.code("\n".join(output[-50:]))  # last 50 lines

# ── Main area ────────────────────────────────────────────────────────────────
st.title("🎓 ScholarAgent — Global Faculty Intelligence")
st.caption(
    "Autonomous multi-agent platform · LangGraph · LangChain · Ollama · "
    "SQLite · ChromaDB · FastAPI · Streamlit"
)

# ── Live Metrics ──────────────────────────────────────────────────────────────
st.subheader("📊 System Metrics")
try:
    s = get_stats()
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("🏛 Universities", s["total_universities"])
    c2.metric("👨‍🏫 Faculty Profiles", s["total_faculty"])
    c3.metric("🎓 PhD Candidates", s["phd_candidates"])
    c4.metric("🌍 Countries", len(s["countries"]))

    if s["countries"]:
        st.subheader("🌏 Country Coverage")
        chart_data = {row["country"]: row["universities"] for row in s["countries"]}
        st.bar_chart(chart_data)
except Exception as e:
    st.warning(f"Could not load metrics: {e}")

st.divider()

# ── Search ────────────────────────────────────────────────────────────────────
st.subheader("🔍 Search Faculty Profiles")

col_q, col_k = st.columns([4, 1])
with col_q:
    query = st.text_input("", placeholder='e.g. "AI machine learning professor" or "robotics PhD faculty"',
                          label_visibility="collapsed")
with col_k:
    top_k = st.slider("Top K", 5, 50, 10)

f1, f2, f3 = st.columns(3)
with f1:
    phd_filter = st.selectbox("PhD Status", ["Any", "PhD only", "No PhD"])
with f2:
    dept_filter = st.text_input("Department keyword", placeholder="CSE, AI, Physics...")
with f3:
    country_filter = selected_country if selected_country != "All" else ""

search_btn = st.button("🔍 Search", type="primary", use_container_width=True)

if search_btn or query:
    if not query.strip():
        st.info("Enter a search query above.")
    else:
        has_phd = True if phd_filter == "PhD only" else (False if phd_filter == "No PhD" else None)

        # Try ChromaDB semantic search first
        results = []
        search_mode_used = "keyword"
        try:
            from agents.embedding_agent import EmbeddingAgent
            from db.chroma import ChromaStore
            emb_agent = EmbeddingAgent()
            chroma = ChromaStore()
            emb = emb_agent.embed(query)
            where = {}
            if country_filter:
                where["country"] = country_filter
            if has_phd is not None:
                where["has_phd"] = str(has_phd)
            res = chroma.search(emb, n_results=top_k, where=where if where else None)
            results = res.get("results", [])
            search_mode_used = "semantic (ChromaDB)"
        except Exception:
            pass

        # Fallback: keyword search on SQLite
        if not results:
            results = search_faculty(
                query.lower(),
                country=country_filter,
                has_phd=has_phd,
                department=dept_filter,
                limit=top_k,
            )
            search_mode_used = "keyword (SQLite)"

        # Dept post-filter
        if dept_filter:
            results = [r for r in results
                       if dept_filter.lower() in str(r.get("department","")).lower()
                       or dept_filter.lower() in str(r.get("text","")).lower()]

        st.success(f"**{len(results)} results** via {search_mode_used}")

        if not results:
            st.info("No results found. Try running a crawl from the sidebar first.")
        else:
            for i, r in enumerate(results[:top_k], 1):
                name = r.get("name") or r.get("text", "Unknown")[:40]
                email = r.get("email", "")
                phd_badge = "✅ PhD" if str(r.get("has_phd","False")) == "True" or r.get("has_completed_phd") == 1 else "❌ No PhD"
                with st.expander(f"#{i}  {name}   {phd_badge}"):
                    a, b = st.columns(2)
                    with a:
                        st.write(f"**Name:** {r.get('name','—')}")
                        st.write(f"**Designation:** {r.get('designation','—')}")
                        st.write(f"**Department:** {r.get('department','—')}")
                        st.write(f"**Qualification:** {r.get('qualification','—')}")
                    with b:
                        st.write(f"**Email:** {email or '—'}")
                        st.write(f"**Country:** {r.get('country','—')}")
                        st.write(f"**Confidence:** {r.get('confidence','—')}")
                        if r.get("source_page"):
                            st.markdown(f"[🔗 Source Page]({r['source_page']})")

st.divider()

# ── All Faculty Table ─────────────────────────────────────────────────────────
with st.expander("📋 Browse All Stored Profiles"):
    try:
        all_f = get_all_faculty(limit=100)
        if all_f:
            import pandas as pd
            df = pd.DataFrame(all_f)
            show_cols = [c for c in ["name","designation","department","qualification",
                                     "country","has_completed_phd","confidence","email"] if c in df.columns]
            st.dataframe(df[show_cols], use_container_width=True, height=400)
        else:
            st.info("No faculty profiles stored yet. Run a crawl from the sidebar.")
    except Exception as e:
        st.error(str(e))

st.caption(
    "ScholarAgent v0.2 · Built with LangGraph · Ollama · SQLite · ChromaDB · Streamlit"
)
