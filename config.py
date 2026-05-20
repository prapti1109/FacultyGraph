from pydantic_settings import BaseSettings, SettingsConfigDict
import os


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = "dev"
    log_level: str = "INFO"
    api_host: str = "127.0.0.1"
    api_port: int = 18000
    dashboard_port: int = 18501

    # SQLite by default — no Docker needed
    db_path: str = "./data/scholar_agent.db"
    chroma_persist_dir: str = "./data/chroma"

    ollama_host: str = "http://localhost:11434"
    ollama_reasoning_model: str = "llama3.1:8b"
    ollama_extraction_model: str = "qwen2.5:7b"
    ollama_embed_model: str = "nomic-embed-text"

    # Global targeting
    target_country: str = "India"
    target_country_code: str = "IN"
    discovery_mode: str = "seed"          # "seed" | "search" | "both"
    max_universities_per_run: int = 50
    country_tlds_path: str = "./data/country_tlds.json"
    seed_universities_path: str = "./data/seed_universities.json"

    # Crawl config — no Playwright, pure httpx
    crawl_max_pages_per_domain: int = 10
    crawl_page_timeout_s: int = 20
    crawl_page_retries: int = 1
    crawl_candidate_page_limit: int = 5   # per university in demo mode


settings = Settings()

# Ensure data dir exists
os.makedirs("./data/chroma", exist_ok=True)
os.makedirs("./data", exist_ok=True)
