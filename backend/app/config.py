"""Runtime configuration, read from the environment once at startup.

Every external dependency has a working default so the API boots with no
network, no database and no model server. Each default is a stand-in that the
named owner replaces through an environment variable; see docs/backend.md.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


def _str(name: str, default: str = "") -> str:
    return os.getenv(name, default).strip()


def _int(name: str, default: int) -> int:
    raw = os.getenv(name, "").strip()
    return int(raw) if raw else default


def _float(name: str, default: float) -> float:
    raw = os.getenv(name, "").strip()
    return float(raw) if raw else default


@dataclass(frozen=True)
class Settings:
    # --- HTTP -------------------------------------------------------------
    api_prefix: str = "/api/v1"
    # --- persistence ------------------------------------------------------
    database_url: str = ""            # DATABASE_URL; empty -> in-memory store
    store_backend: str = "auto"       # auto | memory | postgres
    apply_schema: bool = True         # run db/schema.sql at startup (idempotent)
    schema_path: str = str(REPO_ROOT / "db" / "schema.sql")
    # --- graph checkpointer ----------------------------------------------
    checkpoint_backend: str = "sqlite"   # sqlite | memory
    checkpoint_path: str = "data/checkpoints.sqlite"
    # --- model ------------------------------------------------------------
    llm_provider: str = "template"    # template | ollama | openai
    llm_base_url: str = "http://localhost:11434"
    llm_model: str = "qwen2.5:3b"
    llm_api_key: str = ""
    llm_timeout: float = 30.0
    # --- teammate adapters (empty -> local stand-in) ----------------------
    rag_base_url: str = ""            # Hana: retrieval service
    question_generator_all_topics: bool = False
    question_generator_base_url: str = ""  # Noureen: question generator
    grader_base_url: str = ""         # Noureen: grader
    adapter_timeout: float = 15.0
    grader_attempts: int = 2          # contract doc: validate and retry once
    # --- behaviour --------------------------------------------------------
    retrieval_k: int = 4
    history_turns: int = 6            # earlier turns kept per student thread
    # Browser origins allowed to call the API (the student UI runs on Vite).
    cors_origins: tuple[str, ...] = (
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
    )
    log_level: str = "INFO"


DEFAULT_CORS_ORIGINS = (
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:8000",
    "http://127.0.0.1:8000",
)


def _origins(name: str) -> tuple[str, ...]:
    """Comma-separated list of browser origins; empty or unset keeps the defaults."""
    raw = os.getenv(name, "").strip()
    if not raw:
        return DEFAULT_CORS_ORIGINS
    return tuple(origin.strip().rstrip("/") for origin in raw.split(",") if origin.strip())


def load_settings() -> Settings:
    store_backend = _str("STORE_BACKEND", "auto").lower()
    database_url = _str("DATABASE_URL")
    if store_backend == "auto":
        store_backend = "postgres" if database_url else "memory"
    return Settings(
        api_prefix=_str("API_PREFIX", "/api/v1"),
        database_url=database_url,
        store_backend=store_backend,
        apply_schema=_str("APPLY_SCHEMA", "true").lower() not in {"0", "false", "no"},
        schema_path=_str("SCHEMA_PATH", str(REPO_ROOT / "db" / "schema.sql")),
        checkpoint_backend=_str("CHECKPOINT_BACKEND", "sqlite").lower(),
        checkpoint_path=_str("CHECKPOINT_PATH", "data/checkpoints.sqlite"),
        llm_provider=_str("LLM_PROVIDER", "template").lower(),
        llm_base_url=_str("LLM_BASE_URL", "http://localhost:11434"),
        llm_model=_str("LLM_MODEL", "qwen2.5:3b"),
        llm_api_key=_str("LLM_API_KEY"),
        llm_timeout=_float("LLM_TIMEOUT", 30.0),
        rag_base_url=_str("RAG_BASE_URL"),
        question_generator_base_url=_str("QUESTION_GENERATOR_BASE_URL"),
        question_generator_all_topics=_str(
            "QUESTION_GENERATOR_ALL_TOPICS", "false"
        ).lower() in {"1", "true", "yes"},
        grader_base_url=_str("GRADER_BASE_URL"),
        adapter_timeout=_float("ADAPTER_TIMEOUT", 15.0),
        grader_attempts=_int("GRADER_ATTEMPTS", 2),
        retrieval_k=_int("RETRIEVAL_K", 4),
        history_turns=_int("HISTORY_TURNS", 6),
        cors_origins=_origins("CORS_ALLOW_ORIGINS"),
        log_level=_str("LOG_LEVEL", "INFO").upper(),
    )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return load_settings()
