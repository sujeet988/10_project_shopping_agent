import os

import pytest

import setup_db
from shop.adapters.sqlite_catalog import SqliteCatalog

# Tests must never send traces to LangSmith.
os.environ["LANGSMITH_TRACING"] = "false"


@pytest.fixture
def db_path(tmp_path, monkeypatch):
    """A fresh sample database per test, so the real store.db is never touched."""
    path = str(tmp_path / "store.db")
    monkeypatch.setattr(setup_db, "DB_PATH", path)
    setup_db.create_database()
    return path


@pytest.fixture
def catalog(db_path):
    return SqliteCatalog(db_path)
