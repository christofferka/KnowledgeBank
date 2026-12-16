"""Custom relevance-based search for KnowledgeBank articles."""

from typing import List, Tuple

from models import Article

TITLE_WEIGHT = 10
TAG_WEIGHT = 5
CATEGORY_WEIGHT = 3
CONTENT_WEIGHT = 2
CONTENT_MAX_HITS = 5


def _normalize(text: str) -> str:
    return text.lower().strip()


def _split_query(query: str) -> List[str]:
    """Split a query into lowercase search terms, ignoring empty pieces."""
    return [term for term in _normalize(query).split() if term]


def _score_article(article: Article, terms: List[str]) -> int:
    """Calculate the relevance score of a single article for the given terms."""
    title = _normalize(article.title)
    content = _normalize(article.content)
    category = _normalize(article.category)
    tags = [_normalize(tag) for tag in article.tags]

    score = 0
    for term in terms:
        if term in title:
            score += TITLE_WEIGHT

        for tag in tags:
            if term in tag:
                score += TAG_WEIGHT

        if term in category:
            score += CATEGORY_WEIGHT

        if term:
            occurrences = content.count(term)
            if occurrences > CONTENT_MAX_HITS:
                occurrences = CONTENT_MAX_HITS
            score += occurrences * CONTENT_WEIGHT

    return score


def search_articles(articles: List[Article], query: str) -> List[Tuple[Article, int]]:
    """Rank articles by relevance to the query.

    Returns a list of (article, score) pairs sorted by score descending.
    An empty query returns an empty list so the caller can decide what to show.
    Articles with a score of zero are excluded.
    """
    terms = _split_query(query)
    if not terms:
        return []

    results: List[Tuple[Article, int]] = []
    for article in articles:
        score = _score_article(article, terms)
        if score > 0:
            results.append((article, score))

    results.sort(key=lambda pair: pair[1], reverse=True)
    return results
