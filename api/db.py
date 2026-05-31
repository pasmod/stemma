"""
Connections to Postgres (rules DB) and Elasticsearch (passage index).

Reads from environment:
  DATABASE_URL  e.g. postgresql+psycopg://stemma:stemma@postgres:5432/stemma
  ES_URL        e.g. http://elasticsearch:9200

Defaults target a local docker-compose stack so `python -m uvicorn api.main:app`
works against `make docker-up-infra` without extra env vars.
"""

from __future__ import annotations

import os
from functools import lru_cache

from elasticsearch import Elasticsearch
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker


DATABASE_URL = os.environ.get(
    "DATABASE_URL",
    "postgresql+psycopg://stemma:stemma@localhost:5432/stemma",
)
ES_URL = os.environ.get("ES_URL", "http://localhost:9200")


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    return create_engine(DATABASE_URL, pool_pre_ping=True, future=True)


@lru_cache(maxsize=1)
def _session_factory() -> sessionmaker[Session]:
    return sessionmaker(bind=get_engine(), expire_on_commit=False, future=True)


def get_pg() -> Session:
    """FastAPI dependency: yields a SQLAlchemy session."""
    session = _session_factory()()
    try:
        yield session
    finally:
        session.close()


@lru_cache(maxsize=1)
def get_es() -> Elasticsearch:
    return Elasticsearch(ES_URL, request_timeout=10)


def healthcheck() -> dict:
    """Verify both backends are reachable. Used by /health and the API lifespan."""
    status = {"postgres": "down", "elasticsearch": "down"}
    try:
        with get_engine().connect() as conn:
            conn.exec_driver_sql("SELECT 1")
        status["postgres"] = "up"
    except Exception as e:
        status["postgres"] = f"down: {type(e).__name__}: {e}"
    try:
        if get_es().ping():
            status["elasticsearch"] = "up"
    except Exception as e:
        status["elasticsearch"] = f"down: {type(e).__name__}: {e}"
    return status
