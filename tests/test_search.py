"""Tests for the relevance-based search algorithm."""

from datetime import datetime

from models import Article
from search import search_articles


def make_article(
    article_id: int,
    title: str = "",
    content: str = "placeholder",
    category: str = "",
    tags=None,
) -> Article:
    return Article(
        id=article_id,
        title=title or f"Article {article_id}",
        content=content,
        category=category,
        tags=tags or [],
        created_at=datetime(2026, 1, 1),
        updated_at=datetime(2026, 1, 1),
    )


def test_empty_query_returns_empty_list():
    articles = [make_article(1, title="Python basics")]
    assert search_articles(articles, "") == []
    assert search_articles(articles, "   ") == []


def test_title_match_scores_higher_than_content():
    title_match = make_article(1, title="Python", content="irrelevant text")
    content_match = make_article(2, title="History", content="python python")
    results = search_articles([content_match, title_match], "python")
    assert results[0][0].id == 1
    assert results[0][1] > results[1][1]


def test_case_insensitive_search():
    article = make_article(1, title="PyThOn Guide")
    results = search_articles([article], "PYTHON")
    assert len(results) == 1
    assert results[0][1] == 10


def test_zero_score_articles_excluded():
    article = make_article(1, title="Cooking", content="pasta")
    assert search_articles([article], "python") == []


def test_content_hits_capped_at_five():
    many_hits = make_article(1, title="x", content="python " * 20)
    results = search_articles([many_hits], "python")
    assert results[0][1] == 5 * 2


def test_tag_and_category_matches():
    article = make_article(
        1,
        title="x",
        content="y",
        category="Python",
        tags=["sqlite"],
    )
    results = search_articles([article], "python sqlite")
    # "python" matches category (3), "sqlite" matches tag (5).
    assert results[0][1] == 3 + 5


def test_results_sorted_descending():
    a = make_article(1, title="Python", content="python")
    b = make_article(2, title="Python Python", content="python python python")
    results = search_articles([a, b], "python")
    scores = [score for _, score in results]
    assert scores == sorted(scores, reverse=True)
