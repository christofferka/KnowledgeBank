"""Shared pytest fixtures for KnowledgeBank tests."""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


@pytest.fixture
def temp_db(tmp_path, monkeypatch):
    """Point the database module at a temporary SQLite file for one test."""
    db_file = tmp_path / "test.db"
    monkeypatch.setenv("KNOWLEDGEBANK_DB", str(db_file))

    import database
    database.init_db()
    return db_file


@pytest.fixture
def user_a(temp_db):
    import database
    return database.get_or_create_user("https://issuer.example", "alice-sub", "alice@example.com")


@pytest.fixture
def user_b(temp_db):
    import database
    return database.get_or_create_user("https://issuer.example", "bob-sub", "bob@example.com")
