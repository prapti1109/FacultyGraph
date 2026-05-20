# 🎓 FacultyGraph — Global Academic Talent Intelligence

> **Autonomous multi-agent AI platform** that discovers, navigates, extracts, and semantically searches faculty profiles from universities **worldwide** — any country, at scale.

[![Python](https://img.shields.io/badge/Python-3.11+-blue?logo=python)](https://python.org)
[![LangGraph](https://img.shields.io/badge/LangGraph-0.2+-green)](https://langchain-ai.github.io/langgraph/)
[![Ollama](https://img.shields.io/badge/Ollama-local%20LLM-orange)](https://ollama.com)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

---

## 🌍 What This System Does

FacultyGraph autonomously:

1. **Discovers** university websites for any target country using seed lists + DuckDuckGo search
2. **Navigates** university homepages using an LLM to reason about which links lead to faculty directories
3. **Extracts** structured faculty profiles from raw HTML via hybrid rule-based + LLM extraction
4. **Classifies** qualifications — determines if a faculty member has a completed PhD
5. **Validates** profiles with global confidence scoring (15+ country email TLD recognition)
6. **Embeds** profiles into ChromaDB for semantic vector search
7. **Stores** everything in SQLite with full country metadata
8. **Serves** a semantic search API (FastAPI) and a live intelligence dashboard (Streamlit)

> This is **NOT** a scraper, chatbot, or simple RAG app.
> It is a production-oriented **agentic AI system** with multi-agent coordination, autonomous navigation, semantic reasoning, and local LLM orchestration.

---

## 🏗️ System Architecture

```
                    ┌─────────────────────────┐
                    │  CLI / Streamlit Trigger │
                    │  --country India/USA/UK  │
                    └────────────┬────────────┘
                                 │
                    ┌────────────▼────────────┐
                    │  Discovery Agent         │
                    │  • Seed university lists │
                    │  • DuckDuckGo search     │
                    │  • Country TLD filtering │
                    └────────────┬────────────┘
                                 │
                    ┌────────────▼────────────┐
                    │  Navigation Agent        │
                    │  • LLM link ranking      │  ← Agentic reasoning
                    │  • Keyword fallback      │
                    └────────────┬────────────┘
                                 │
                    ┌────────────▼────────────┐
                    │  Extraction Agent        │
                    │  • Rule-based (fast)     │
                    │  • LLM fallback          │
                    └────────────┬────────────┘
                                 │
                    ┌────────────▼────────────┐
                    │  Qualification Agent     │
                    │  • PhD classifier        │  ← Semantic reasoning
                    │  • Regex fast-path       │
                    └────────────┬────────────┘
                                 │
                    ┌────────────▼────────────┐
                    │  Validation Agent        │
                    │  • Confidence scoring    │
                    │  • Global email TLDs     │
                    │  • Deduplication         │
                    └────────────┬────────────┘
                                 │
                    ┌────────────▼────────────┐
                    │  Embedding Agent         │
                    │  • nomic-embed-text      │
                    │  • ChromaDB storage      │
                    └────────────┬────────────┘
                                 │
                    ┌────────────▼────────────┐
                    │  SQLite + ChromaDB       │
                    └────────────┬────────────┘
                                 │
                    ┌────────────▼────────────┐
                    │  FastAPI + Streamlit     │
                    │  Semantic Search UI      │
                    └─────────────────────────┘
```

---

## 🌐 Supported Countries

| Country | TLDs Recognised | Discovery Sources |
|---------|-----------------|-------------------|
| 🇮🇳 India | `.ac.in`, `.edu.in` | UGC seeds, NIRF, AICTE, DuckDuckGo |
| 🇺🇸 USA | `.edu` | Carnegie Classification, DuckDuckGo |
| 🇬🇧 UK | `.ac.uk` | HESA seeds, DuckDuckGo |
| 🇦🇺 Australia | `.edu.au` | TEQSA seeds, DuckDuckGo |
| 🇨🇦 Canada | `.ca` | Seeds + DuckDuckGo |
| 🇩🇪 Germany | `.de` | Seeds + DuckDuckGo |
| 🇯🇵 Japan | `.ac.jp` | Seeds + DuckDuckGo |
| 🇸🇬 Singapore | `.edu.sg` | NUS/NTU/SMU seeds |
| 🇨🇳 China | `.edu.cn` | Seeds + DuckDuckGo |
| 🌍 World | All above | Combined |

> **To add a new country:** edit `data/country_tlds.json` only — no code changes needed.

---

## 📁 Project Structure

```
FacultyGraph/
├── agents/
│   ├── discovery_agent.py     # University discovery (seed + web search)
│   ├── navigation_agent.py    # LLM-powered faculty page ranking
│   ├── extraction_agent.py    # Hybrid rule-based + LLM profile extraction
│   ├── qualification_agent.py # PhD classification (regex fast-path + LLM)
│   ├── validation_agent.py    # Global confidence scoring + deduplication
│   ├── embedding_agent.py     # nomic-embed-text via Ollama
│   └── models.py              # FacultyProfile Pydantic model
│
├── graph/
│   ├── workflow.py            # LangGraph pipeline (discover→navigate→extract→store)
│   └── state.py               # CrawlState TypedDict (country-aware)
│
├── crawler/
│   ├── browser.py             # httpx async fetcher (no Playwright needed)
│   └── parser.py              # Link extraction + keyword ranking
│
├── db/
│   ├── postgres.py            # SQLite persistence (no Docker needed)
│   └── chroma.py              # ChromaDB vector store wrapper
│
├── api/
│   └── server.py              # FastAPI: /search /stats /countries /run
│
├── dashboard/
│   └── streamlit_app.py       # Live dashboard (country selector, metrics, search)
│
├── data/
│   ├── country_tlds.json      # Country → TLD + DuckDuckGo query mapping
│   └── seed_universities.json # Known university seeds per country
│
├── utils/
│   ├── prompts.py             # Country-aware LLM prompt templates
│   ├── logger.py              # Structured logging
│   └── validators.py          # Email validator
│
├── demo.py                    # ⚡ All-in-one demo (auto-installs + runs everything)
├── main.py                    # CLI entry point
├── config.py                  # Pydantic settings (all env-configurable)
├── requirements.txt
├── setup.bat                  # Windows one-click setup
├── run.bat                    # Windows one-click run
└── .env.example
```

---

## ⚡ Quickstart

### Option A — One command demo (recommended)

```bash
git clone https://github.com/prapti1109/FacultyGraph.git
cd FacultyGraph
python demo.py
```

`demo.py` auto-installs dependencies, runs the pipeline on 2 Indian universities, prints results, and launches the Streamlit dashboard.

**Requirements:** Python 3.11+ · Ollama running locally

---

### Option B — Full modular setup

**1. Clone and install**
```bash
git clone https://github.com/prapti1109/FacultyGraph.git
cd FacultyGraph
pip install -r requirements.txt
```

**2. Pull Ollama models**
```bash
ollama pull llama3.1:8b        # Navigation + PhD reasoning
ollama pull qwen2.5:7b         # Fast faculty extraction
ollama pull nomic-embed-text   # Semantic embeddings
```

**3. Configure**
```bash
cp .env.example .env
# Edit .env to change country, Ollama models, etc.
```

**4. Run pipeline**
```bash
# India (default, seed mode — fastest)
python main.py --country India --mode seed --max-unis 5

# USA universities
python main.py --country USA --mode search --max-unis 20

# UK
python main.py --country UK --mode both --max-unis 10

# Global crawl
python main.py --country World --mode seed
```

**5. Start API server**
```bash
python -m uvicorn api.server:app --host 127.0.0.1 --port 18000 --reload
```

**6. Launch dashboard**
```bash
python -m streamlit run dashboard/streamlit_app.py --server.port 18501
```
Open: **http://localhost:18501**

---

## 🔍 Semantic Search Examples

**Via dashboard:** Type any natural language query like:
- `"Find AI and machine learning professors with PhD"`
- `"Robotics faculty India no PhD"`
- `"Computer vision researcher UK"`

**Via API:**
```bash
# Semantic search with filters
curl -X POST http://localhost:18000/search \
  -H "Content-Type: application/json" \
  -d '{
    "query": "machine learning professor",
    "country": "India",
    "has_phd": true,
    "top_k": 10
  }'

# System stats
curl http://localhost:18000/stats

# Countries indexed
curl http://localhost:18000/countries

# Trigger a new crawl run
curl -X POST http://localhost:18000/run \
  -d '{"country": "USA", "mode": "seed", "max_unis": 10}'
```

---

## ⚙️ Configuration

All settings in `config.py`, overridable via `.env`:

| Setting | Default | Description |
|---------|---------|-------------|
| `TARGET_COUNTRY` | `India` | Country to crawl |
| `DISCOVERY_MODE` | `seed` | `seed` / `search` / `both` |
| `MAX_UNIVERSITIES_PER_RUN` | `5` | Cap per pipeline run |
| `OLLAMA_REASONING_MODEL` | `llama3.1:8b` | PhD reasoning + navigation |
| `OLLAMA_EXTRACTION_MODEL` | `qwen2.5:7b` | Profile extraction |
| `OLLAMA_EMBED_MODEL` | `nomic-embed-text` | Semantic embeddings |
| `CRAWL_PAGE_TIMEOUT_S` | `20` | Seconds per page fetch |
| `CRAWL_CANDIDATE_PAGE_LIMIT` | `5` | Faculty pages per university |

---

## 🧠 What Makes This Strong

| Capability | Implementation |
|------------|----------------|
| **Agentic AI** | LLM decides which links to navigate — not hardcoded URLs |
| **Multi-agent coordination** | LangGraph orchestrates 6 specialised agents |
| **Global scalability** | Country-configurable at runtime via `--country` flag |
| **Semantic extraction** | LLM parses messy HTML into structured JSON profiles |
| **PhD reasoning** | LLM classifies ambiguous qualification text |
| **Vector search** | ChromaDB + nomic-embed-text for natural language retrieval |
| **Zero infrastructure** | SQLite + httpx — no Docker, no PostgreSQL, no Playwright |
| **Local LLM** | Runs entirely on Ollama — zero API costs |

---

## 📊 Database Schema (SQLite)

```sql
universities  (id, name, domain, country, country_code, tier, discovered_at)
faculty       (id, university_id, name, designation, qualification, department,
               email, profile_url, country, has_completed_phd, confidence, source_page)
crawl_logs    (id, domain, url, status, http_status, message, crawl_time)
discovery_runs(id, target_country, mode, universities_found, profiles_extracted, ...)
```

---

## 🛣️ Roadmap

- [ ] Async concurrent crawling (multiple universities in parallel)
- [ ] PDF faculty list parsing (PyMuPDF + OCR)
- [ ] CAPTCHA detection and adaptive retry
- [ ] UGC / NIRF / AICTE structured data ingestion
- [ ] LangSmith observability tracing
- [ ] Evaluation benchmark (precision/recall on 100 labelled profiles)
- [ ] Docker Compose (PostgreSQL + Redis) for production scale
- [ ] CSV / JSON export API

---

## 📄 License

MIT — see [LICENSE](LICENSE)

---

## 🙋 Author

**Prapti** — [GitHub](https://github.com/prapti1109)

> Built as a demonstration of production-grade agentic AI engineering:
> autonomous navigation · multi-agent coordination · local LLM orchestration · semantic retrieval pipelines
