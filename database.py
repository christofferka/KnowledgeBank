"""SQLite storage for KnowledgeBank.

The database keeps two tables:

- ``users``: one row per authenticated identity. Users are keyed on the
  OIDC issuer + subject pair so that a user keeps the same local id even
  if they later change their email address.
- ``articles``: owned by a user via ``user_id``. Articles without an
  owner (``user_id IS NULL``) exist only as leftovers from older,
  single-user installations and are never returned by the application.
"""

import logging
import shutil
import sqlite3
from datetime import datetime
from pathlib import Path

from models import Article

logger = logging.getLogger(__name__)

DEFAULT_DB_PATH = Path(__file__).parent / "knowledgebank.db"


def _db_path() -> Path:
    """Return the SQLite file to use.

    Resolved on every call so that tests can point to a temporary file
    by setting the ``KNOWLEDGEBANK_DB`` environment variable.
    """
    import os
    return Path(os.environ.get("KNOWLEDGEBANK_DB", DEFAULT_DB_PATH))


def get_connection() -> sqlite3.Connection:
    """Open a new SQLite connection with sensible defaults."""
    connection = sqlite3.connect(_db_path())
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def _column_exists(connection: sqlite3.Connection, table: str, column: str) -> bool:
    rows = connection.execute(f"PRAGMA table_info({table})").fetchall()
    return any(row["name"] == column for row in rows)


def _backup_once(db_path: Path) -> None:
    """Copy the database next to itself before a migration runs."""
    if not db_path.exists():
        return
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup_path = db_path.with_suffix(db_path.suffix + f".bak-{timestamp}")
    if backup_path.exists():
        return
    shutil.copy2(db_path, backup_path)
    logger.info("Created database backup at %s", backup_path)


def init_db() -> None:
    """Create tables and apply additive migrations."""
    db_path = _db_path()
    needs_backup = db_path.exists()

    with get_connection() as connection:
        connection.execute("PRAGMA journal_mode = WAL")
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                iss TEXT NOT NULL,
                sub TEXT NOT NULL,
                email TEXT NOT NULL,
                created_at TEXT NOT NULL,
                UNIQUE (iss, sub)
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS articles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )

        migrations = [
            ("articles", "category", "ALTER TABLE articles ADD COLUMN category TEXT NOT NULL DEFAULT ''"),
            ("articles", "tags", "ALTER TABLE articles ADD COLUMN tags TEXT NOT NULL DEFAULT ''"),
            ("articles", "source", "ALTER TABLE articles ADD COLUMN source TEXT NOT NULL DEFAULT ''"),
            ("articles", "user_id", "ALTER TABLE articles ADD COLUMN user_id INTEGER REFERENCES users(id)"),
        ]
        pending = [sql for table, col, sql in migrations if not _column_exists(connection, table, col)]

        if pending and needs_backup:
            _backup_once(db_path)

        for sql in pending:
            connection.execute(sql)


def get_or_create_user(iss: str, sub: str, email: str) -> int:
    """Return the local user id for the given OIDC identity, creating a row if needed."""
    now = datetime.now().isoformat()
    with get_connection() as connection:
        row = connection.execute(
            "SELECT id FROM users WHERE iss = ? AND sub = ?", (iss, sub)
        ).fetchone()
        if row is not None:
            connection.execute(
                "UPDATE users SET email = ? WHERE id = ?", (email, row["id"])
            )
            return int(row["id"])

        cursor = connection.execute(
            "INSERT INTO users (iss, sub, email, created_at) VALUES (?, ?, ?, ?)",
            (iss, sub, email, now),
        )
        return int(cursor.lastrowid)


def _tags_to_text(tags: list[str]) -> str:
    return ",".join(tag.strip() for tag in tags if tag.strip())


def _text_to_tags(text: str) -> list[str]:
    if not text:
        return []
    return [tag.strip() for tag in text.split(",") if tag.strip()]


def _row_to_article(row: sqlite3.Row) -> Article:
    return Article(
        id=row["id"],
        title=row["title"],
        content=row["content"],
        category=row["category"],
        tags=_text_to_tags(row["tags"]),
        source=row["source"],
        created_at=datetime.fromisoformat(row["created_at"]),
        updated_at=datetime.fromisoformat(row["updated_at"]),
    )


def create_article(
    user_id: int,
    title: str,
    content: str,
    category: str = "",
    tags: list[str] | None = None,
    source: str = "",
) -> int:
    """Insert a new article owned by the given user and return its id."""
    now = datetime.now().isoformat()
    tags_text = _tags_to_text(tags or [])
    with get_connection() as connection:
        cursor = connection.execute(
            """
            INSERT INTO articles (user_id, title, content, category, tags, source, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (user_id, title, content, category, tags_text, source, now, now),
        )
        return int(cursor.lastrowid)


def list_articles(user_id: int, category: str = "") -> list[Article]:
    """Return the articles owned by the given user, optionally filtered by category."""
    with get_connection() as connection:
        if category:
            rows = connection.execute(
                "SELECT * FROM articles WHERE user_id = ? AND category = ? ORDER BY updated_at DESC",
                (user_id, category),
            ).fetchall()
        else:
            rows = connection.execute(
                "SELECT * FROM articles WHERE user_id = ? ORDER BY updated_at DESC",
                (user_id,),
            ).fetchall()
    return [_row_to_article(row) for row in rows]


def list_categories(user_id: int) -> list[str]:
    """Return the distinct non-empty categories used by the given user's articles."""
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT DISTINCT category FROM articles
            WHERE user_id = ? AND category != ''
            ORDER BY category
            """,
            (user_id,),
        ).fetchall()
    return [row["category"] for row in rows]


def get_article(user_id: int, article_id: int) -> Article | None:
    """Return an article by id if it belongs to the given user, else None."""
    with get_connection() as connection:
        row = connection.execute(
            "SELECT * FROM articles WHERE id = ? AND user_id = ?",
            (article_id, user_id),
        ).fetchone()
    return _row_to_article(row) if row else None


def update_article(
    user_id: int,
    article_id: int,
    title: str,
    content: str,
    category: str = "",
    tags: list[str] | None = None,
    source: str = "",
) -> bool:
    """Update an article owned by the given user. Return True if a row was updated."""
    now = datetime.now().isoformat()
    tags_text = _tags_to_text(tags or [])
    with get_connection() as connection:
        cursor = connection.execute(
            """
            UPDATE articles
            SET title = ?, content = ?, category = ?, tags = ?, source = ?, updated_at = ?
            WHERE id = ? AND user_id = ?
            """,
            (title, content, category, tags_text, source, now, article_id, user_id),
        )
        return cursor.rowcount > 0


def delete_article(user_id: int, article_id: int) -> bool:
    """Delete an article owned by the given user. Return True if a row was deleted."""
    with get_connection() as connection:
        cursor = connection.execute(
            "DELETE FROM articles WHERE id = ? AND user_id = ?",
            (article_id, user_id),
        )
        return cursor.rowcount > 0
