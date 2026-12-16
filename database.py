import sqlite3
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from models import Article

DB_PATH = Path(__file__).parent / "knowledgebank.db"


def get_connection() -> sqlite3.Connection:
    """Open a new SQLite connection with row access by column name."""
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def _column_exists(connection: sqlite3.Connection, column: str) -> bool:
    rows = connection.execute("PRAGMA table_info(articles)").fetchall()
    return any(row["name"] == column for row in rows)


def init_db() -> None:
    """Create the articles table if missing, and add new columns for Phase 2."""
    with get_connection() as connection:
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
        # Add Phase 2 columns without deleting existing user data.
        if not _column_exists(connection, "category"):
            connection.execute("ALTER TABLE articles ADD COLUMN category TEXT NOT NULL DEFAULT ''")
        if not _column_exists(connection, "tags"):
            connection.execute("ALTER TABLE articles ADD COLUMN tags TEXT NOT NULL DEFAULT ''")
        if not _column_exists(connection, "source"):
            connection.execute("ALTER TABLE articles ADD COLUMN source TEXT NOT NULL DEFAULT ''")


def _tags_to_text(tags: List[str]) -> str:
    return ",".join(tag.strip() for tag in tags if tag.strip())


def _text_to_tags(text: str) -> List[str]:
    if not text:
        return []
    return [tag.strip() for tag in text.split(",") if tag.strip()]


def _row_to_article(row: sqlite3.Row) -> Article:
    return Article(
        id=row["id"],
        title=row["title"],
        content=row["content"],
        category=row["category"] if "category" in row.keys() else "",
        tags=_text_to_tags(row["tags"] if "tags" in row.keys() else ""),
        source=row["source"] if "source" in row.keys() else "",
        created_at=datetime.fromisoformat(row["created_at"]),
        updated_at=datetime.fromisoformat(row["updated_at"]),
    )


def create_article(
    title: str,
    content: str,
    category: str = "",
    tags: Optional[List[str]] = None,
    source: str = "",
) -> int:
    """Insert a new article and return its id."""
    now = datetime.now().isoformat()
    tags_text = _tags_to_text(tags or [])
    with get_connection() as connection:
        cursor = connection.execute(
            """
            INSERT INTO articles (title, content, category, tags, source, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (title, content, category, tags_text, source, now, now),
        )
        return cursor.lastrowid


def list_articles(category: str = "") -> List[Article]:
    """Return all articles, optionally filtered by category."""
    with get_connection() as connection:
        if category:
            rows = connection.execute(
                "SELECT * FROM articles WHERE category = ? ORDER BY updated_at DESC",
                (category,),
            ).fetchall()
        else:
            rows = connection.execute(
                "SELECT * FROM articles ORDER BY updated_at DESC"
            ).fetchall()
    return [_row_to_article(row) for row in rows]


def list_categories() -> List[str]:
    """Return the distinct non-empty categories currently in use."""
    with get_connection() as connection:
        rows = connection.execute(
            "SELECT DISTINCT category FROM articles WHERE category != '' ORDER BY category"
        ).fetchall()
    return [row["category"] for row in rows]


def get_article(article_id: int) -> Optional[Article]:
    """Return a single article by id, or None if not found."""
    with get_connection() as connection:
        row = connection.execute(
            "SELECT * FROM articles WHERE id = ?", (article_id,)
        ).fetchone()
    return _row_to_article(row) if row else None


def update_article(
    article_id: int,
    title: str,
    content: str,
    category: str = "",
    tags: Optional[List[str]] = None,
    source: str = "",
) -> None:
    """Update the fields of an existing article."""
    now = datetime.now().isoformat()
    tags_text = _tags_to_text(tags or [])
    with get_connection() as connection:
        connection.execute(
            """
            UPDATE articles
            SET title = ?, content = ?, category = ?, tags = ?, source = ?, updated_at = ?
            WHERE id = ?
            """,
            (title, content, category, tags_text, source, now, article_id),
        )


def delete_article(article_id: int) -> None:
    """Delete an article by id."""
    with get_connection() as connection:
        connection.execute("DELETE FROM articles WHERE id = ?", (article_id,))
