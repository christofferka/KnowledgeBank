"""Per-user isolation: no user can read, update or delete another user's articles."""

import sqlite3

import pytest

import database


def test_get_or_create_user_is_idempotent(temp_db):
    first = database.get_or_create_user("iss", "sub-1", "a@example.com")
    second = database.get_or_create_user("iss", "sub-1", "a@example.com")
    assert first == second


def test_get_or_create_user_updates_email(temp_db):
    user_id = database.get_or_create_user("iss", "sub-1", "old@example.com")
    database.get_or_create_user("iss", "sub-1", "new@example.com")
    with database.get_connection() as connection:
        row = connection.execute("SELECT email FROM users WHERE id = ?", (user_id,)).fetchone()
    assert row["email"] == "new@example.com"


def test_different_subs_are_different_users(temp_db):
    a = database.get_or_create_user("iss", "sub-1", "a@example.com")
    b = database.get_or_create_user("iss", "sub-2", "b@example.com")
    assert a != b


def test_list_only_returns_own_articles(user_a, user_b):
    database.create_article(user_a, title="Alice note", content="x")
    database.create_article(user_b, title="Bob note", content="y")

    alice_list = database.list_articles(user_a)
    bob_list = database.list_articles(user_b)

    assert [a.title for a in alice_list] == ["Alice note"]
    assert [a.title for a in bob_list] == ["Bob note"]


def test_cannot_get_other_users_article(user_a, user_b):
    article_id = database.create_article(user_a, title="Private", content="x")
    assert database.get_article(user_b, article_id) is None


def test_cannot_update_other_users_article(user_a, user_b):
    article_id = database.create_article(user_a, title="Original", content="x")
    changed = database.update_article(
        user_b, article_id, title="Hacked", content="z", category="", tags=[], source=""
    )
    assert changed is False
    article = database.get_article(user_a, article_id)
    assert article.title == "Original"


def test_cannot_delete_other_users_article(user_a, user_b):
    article_id = database.create_article(user_a, title="Keep me", content="x")
    deleted = database.delete_article(user_b, article_id)
    assert deleted is False
    assert database.get_article(user_a, article_id) is not None


def test_categories_are_scoped_per_user(user_a, user_b):
    database.create_article(user_a, title="A", content="a", category="Python")
    database.create_article(user_b, title="B", content="b", category="History")
    assert database.list_categories(user_a) == ["Python"]
    assert database.list_categories(user_b) == ["History"]


def test_category_filter_is_scoped_per_user(user_a, user_b):
    database.create_article(user_a, title="A", content="a", category="Shared")
    database.create_article(user_b, title="B", content="b", category="Shared")
    assert len(database.list_articles(user_a, category="Shared")) == 1


def test_foreign_key_enforcement_blocks_unknown_user(temp_db):
    with pytest.raises(sqlite3.IntegrityError):
        database.create_article(99999, title="Orphan", content="x")


def test_legacy_articles_without_owner_are_invisible(tmp_path, monkeypatch):
    """Articles that pre-date the multi-user migration have user_id NULL and must never be listed."""
    db_file = tmp_path / "legacy.db"
    monkeypatch.setenv("KNOWLEDGEBANK_DB", str(db_file))

    # Build a "pre-migration" database by hand.
    legacy = sqlite3.connect(db_file)
    legacy.execute(
        """
        CREATE TABLE articles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            content TEXT NOT NULL,
            category TEXT NOT NULL DEFAULT '',
            tags TEXT NOT NULL DEFAULT '',
            source TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """
    )
    legacy.execute(
        "INSERT INTO articles (title, content, created_at, updated_at) VALUES (?, ?, ?, ?)",
        ("Legacy", "old content", "2024-01-01T00:00:00", "2024-01-01T00:00:00"),
    )
    legacy.commit()
    legacy.close()

    database.init_db()
    user_id = database.get_or_create_user("iss", "sub", "u@example.com")

    assert database.list_articles(user_id) == []

    # The legacy row is still in the file (not deleted), just not owned.
    with database.get_connection() as connection:
        rows = connection.execute("SELECT COUNT(*) AS n FROM articles").fetchone()
    assert rows["n"] == 1

    # A backup file was created next to the database.
    backups = list(tmp_path.glob("legacy.db.bak-*"))
    assert len(backups) == 1
