"""App settings, read from environment variables / the .env file.

DataForSEO credentials normally come from the in-app Settings page (saved in the local SQLite file,
never committed). DATAFORSEO_LOGIN / DATAFORSEO_PASSWORD in .env still work as a fallback.
"""
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(ROOT / ".env", ".env"), env_file_encoding="utf-8", extra="ignore"
    )

    # Optional fallback credentials (the Settings page takes priority). Never sent to the browser.
    dataforseo_login: str = ""
    dataforseo_password: str = ""
    dataforseo_base_url: str = "https://api.dataforseo.com/v3"

    # Serve bundled sample responses instead of calling the API (no creds, no cost).
    dataforseo_mock: bool = False

    # Storage
    database_path: str = str(ROOT / "data" / "app.db")
    cache_ttl_days: int = 7
    locations_ttl_days: int = 30

    # Spend control (USD). 0 = no cap.
    daily_spend_cap_usd: float = 2.0

    # Ranked Keywords price model, used only for the estimate shown before a fetch.
    # Check https://dataforseo.com/pricing. The real cost of every call is read from the response.
    price_per_task: float = 0.012
    price_per_row: float = 0.00012

    # Keywords per fetch (DataForSEO returns at most 1000 per call).
    keywords_limit: int = 1000
    # With "Merge near-duplicates" on, fetch this many rows (a second request for the rows past 1000),
    # merge the variants, then keep the top keywords_limit.
    merge_fetch_limit: int = 1300

    # Defaults for the UI
    default_country_iso: str = "AU"
    default_language_code: str = "en"

    cors_origins: str = "http://localhost:5175"


@lru_cache
def get_settings() -> Settings:
    return Settings()
