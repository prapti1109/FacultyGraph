-- Universities table: tracks each discovered university domain with country metadata
CREATE TABLE IF NOT EXISTS universities (
    id               SERIAL PRIMARY KEY,
    university_name  TEXT,
    domain           TEXT UNIQUE NOT NULL,
    country          TEXT,          -- e.g. "India", "USA", "UK"
    country_code     TEXT,          -- ISO 3166-1 alpha-2, e.g. "IN", "US", "GB"
    state            TEXT,          -- State / province (optional)
    city             TEXT,          -- City (optional)
    tier             TEXT,          -- "T1", "T2", "T3"
    website_url      TEXT,          -- Canonical website URL
    discovered_at    TIMESTAMP DEFAULT NOW()
);

-- Faculty table: structured faculty profiles extracted from university pages
CREATE TABLE IF NOT EXISTS faculty (
    id                SERIAL PRIMARY KEY,
    university_id     INTEGER REFERENCES universities(id) ON DELETE CASCADE,
    name              TEXT NOT NULL,
    designation       TEXT,
    qualification     TEXT,
    department        TEXT,
    email             TEXT UNIQUE,
    profile_url       TEXT,
    research_interests TEXT,        -- Free text: AI, ML, NLP, etc.
    country           TEXT,         -- Denormalized from university for fast queries
    has_completed_phd BOOLEAN DEFAULT FALSE,
    confidence        DOUBLE PRECISION DEFAULT 0.0,
    source_page       TEXT,
    created_at        TIMESTAMP DEFAULT NOW()
);

-- Crawl logs: records every URL attempted with status and timing
CREATE TABLE IF NOT EXISTS crawl_logs (
    id                SERIAL PRIMARY KEY,
    university_domain TEXT,
    url               TEXT NOT NULL,
    status            TEXT NOT NULL,   -- "ok", "timeout", "error", "blocked"
    http_status       INTEGER,
    message           TEXT,
    crawl_time        TIMESTAMP DEFAULT NOW()
);

-- Discovery runs: metadata about each full pipeline run
CREATE TABLE IF NOT EXISTS discovery_runs (
    id                  SERIAL PRIMARY KEY,
    target_country      TEXT NOT NULL,
    target_country_code TEXT,
    discovery_mode      TEXT,          -- "seed", "search", "both"
    universities_found  INTEGER DEFAULT 0,
    pages_crawled       INTEGER DEFAULT 0,
    profiles_extracted  INTEGER DEFAULT 0,
    phd_candidates      INTEGER DEFAULT 0,
    started_at          TIMESTAMP DEFAULT NOW(),
    finished_at         TIMESTAMP
);
