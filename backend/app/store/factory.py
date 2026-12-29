"""Pick the store the settings ask for."""
from __future__ import annotations

import logging

from ..config import Settings
from .memory import MemoryStore
from .postgres import PostgresStore

log = logging.getLogger("tutor.store")


def build_store(settings: Settings):
    if settings.store_backend == "postgres":
        log.info("using Postgres store")
        return PostgresStore(
            settings.database_url,
            schema_path=settings.schema_path,
            apply_schema=settings.apply_schema,
        )
    log.info("using in-memory store (set DATABASE_URL for Postgres)")
    return MemoryStore()
