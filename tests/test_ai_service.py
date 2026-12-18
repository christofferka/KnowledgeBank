"""Tests for the optional AI integration.

External HTTP calls are mocked so these tests require no API key and
incur no API costs.
"""

import json

import pytest

import ai_service


class FakeResponse:
    def __init__(self, status_code: int, body: dict):
        self.status_code = status_code
        self._body = body

    def json(self):
        return self._body


def _anthropic_text_response(payload: dict) -> FakeResponse:
    return FakeResponse(
        200,
        {"content": [{"type": "text", "text": json.dumps(payload)}]},
    )


def test_is_configured_reflects_key():
    assert ai_service.is_configured("") is False
    assert ai_service.is_configured(None) is False
    assert ai_service.is_configured("   ") is False
    assert ai_service.is_configured("abc") is True


def test_missing_api_key_raises():
    with pytest.raises(ai_service.AIServiceError):
        ai_service.analyze_article("hello", "")


def test_successful_analysis(monkeypatch):
    fake = _anthropic_text_response(
        {
            "summary": "Short summary.",
            "key_points": ["Point A", "Point B"],
            "suggested_tags": ["python", "test"],
        }
    )
    monkeypatch.setattr(ai_service.requests, "post", lambda *a, **kw: fake)

    result = ai_service.analyze_article("Some article content.", "test-key")
    assert result.summary == "Short summary."
    assert result.key_points == ["Point A", "Point B"]
    assert result.suggested_tags == ["python", "test"]


def test_http_error_raises(monkeypatch):
    monkeypatch.setattr(
        ai_service.requests, "post", lambda *a, **kw: FakeResponse(500, {})
    )
    with pytest.raises(ai_service.AIServiceError):
        ai_service.analyze_article("hello", "test-key")


def test_invalid_json_raises(monkeypatch):
    fake = FakeResponse(
        200, {"content": [{"type": "text", "text": "not json at all"}]}
    )
    monkeypatch.setattr(ai_service.requests, "post", lambda *a, **kw: fake)
    with pytest.raises(ai_service.AIServiceError):
        ai_service.analyze_article("hello", "test-key")


def test_invalid_schema_raises(monkeypatch):
    fake = _anthropic_text_response({"summary": "", "key_points": [], "suggested_tags": []})
    monkeypatch.setattr(ai_service.requests, "post", lambda *a, **kw: fake)
    with pytest.raises(ai_service.AIServiceError):
        ai_service.analyze_article("hello", "test-key")


def test_network_error_raises(monkeypatch):
    def raise_timeout(*args, **kwargs):
        raise ai_service.requests.Timeout("slow")

    monkeypatch.setattr(ai_service.requests, "post", raise_timeout)
    with pytest.raises(ai_service.AIServiceError):
        ai_service.analyze_article("hello", "test-key")


def test_was_content_truncated():
    short = "a" * 10
    long = "a" * (ai_service.MAX_CONTENT_CHARS + 1)
    assert ai_service.was_content_truncated(short) is False
    assert ai_service.was_content_truncated(long) is True
