"""Tests for the database CRUD operations using a temporary SQLite file."""

import database


def test_create_and_get(user_a):
    article_id = database.create_article(
        user_a,
        title="First",
        content="Hello world",
        category="Python",
        tags=["sqlite", "test"],
        source="https://example.com",
    )
    article = database.get_article(user_a, article_id)
    assert article is not None
    assert article.title == "First"
    assert article.content == "Hello world"
    assert article.category == "Python"
    assert article.tags == ["sqlite", "test"]
    assert article.source == "https://example.com"


def test_list_articles_sorted_by_updated(user_a):
    first_id = database.create_article(user_a, title="A", content="a")
    second_id = database.create_article(user_a, title="B", content="b")
    articles = database.list_articles(user_a)
    assert [a.id for a in articles[:2]] == [second_id, first_id]


def test_list_articles_filtered_by_category(user_a):
    database.create_article(user_a, title="A", content="a", category="Python")
    database.create_article(user_a, title="B", content="b", category="History")
    python_only = database.list_articles(user_a, category="Python")
    assert len(python_only) == 1
    assert python_only[0].title == "A"


def test_list_categories(user_a):
    database.create_article(user_a, title="A", content="a", category="Python")
    database.create_article(user_a, title="B", content="b", category="History")
    database.create_article(user_a, title="C", content="c", category="")
    assert database.list_categories(user_a) == ["History", "Python"]


def test_update_article(user_a):
    article_id = database.create_article(user_a, title="Old", content="Old body")
    updated = database.update_article(
        user_a,
        article_id,
        title="New",
        content="New body",
        category="Python",
        tags=["x"],
        source="",
    )
    assert updated is True
    article = database.get_article(user_a, article_id)
    assert article.title == "New"
    assert article.content == "New body"
    assert article.category == "Python"
    assert article.tags == ["x"]


def test_delete_article(user_a):
    article_id = database.create_article(user_a, title="Delete me", content="bye")
    assert database.delete_article(user_a, article_id) is True
    assert database.get_article(user_a, article_id) is None


def test_get_missing_article_returns_none(user_a):
    assert database.get_article(user_a, 999) is None
