"""Tests for the Pydantic Article model."""

import pytest
from pydantic import ValidationError

from models import Article


def test_valid_article():
    article = Article(title="Hello", content="World")
    assert article.title == "Hello"
    assert article.content == "World"
    assert article.category == ""
    assert article.tags == []
    assert article.source == ""


def test_missing_title_rejected():
    with pytest.raises(ValidationError):
        Article(title="", content="World")


def test_missing_content_rejected():
    with pytest.raises(ValidationError):
        Article(title="Hello", content="")


def test_title_length_limit():
    with pytest.raises(ValidationError):
        Article(title="x" * 201, content="hi")


def test_optional_fields_accepted():
    article = Article(
        title="Hello",
        content="World",
        category="Python",
        tags=["sqlite", "tutorial"],
        source="https://example.com",
    )
    assert article.category == "Python"
    assert article.tags == ["sqlite", "tutorial"]
    assert article.source == "https://example.com"
