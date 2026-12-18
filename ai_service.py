"""Optional AI analysis of an article using the Anthropic Messages API.

The API key is supplied by the caller (entered by the user in the UI).
One simple HTTP request is made per analysis; no chatbot, embeddings or
background jobs are involved.
"""

import json
import logging

import requests
from pydantic import BaseModel, Field, ValidationError

logger = logging.getLogger(__name__)

ANTHROPIC_URL = "https://api.anthropic.com/v1/messages"
ANTHROPIC_VERSION = "2023-06-01"
MODEL = "claude-haiku-4-5-20251001"
REQUEST_TIMEOUT_SECONDS = 30
MAX_CONTENT_CHARS = 6000
MAX_TOKENS = 1024


class AIServiceError(Exception):
    """Raised for configuration, network or response problems."""


class ArticleSuggestions(BaseModel):
    """Structured suggestions returned by the AI service."""

    summary: str = Field(min_length=1)
    key_points: list[str] = []
    suggested_tags: list[str] = []


def is_configured(api_key: str | None = None) -> bool:
    """Return True when an API key has been supplied."""
    return bool((api_key or "").strip())


def _build_prompt(content: str) -> str:
    return (
        "Analyze the following article. Respond with a single JSON object "
        "containing the keys 'summary' (a short paragraph), 'key_points' "
        "(a list of short strings) and 'suggested_tags' (a list of short "
        "lowercase tag strings). Do not include any text outside the JSON.\n\n"
        "ARTICLE:\n"
        f"{content}"
    )


def _extract_json(text: str) -> dict:
    """Return the first JSON object found in the given text."""
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end < start:
        raise ValueError("No JSON object found in the AI response.")
    return json.loads(text[start : end + 1])


def analyze_article(content: str, api_key: str) -> ArticleSuggestions:
    """Send the article content to Anthropic and return validated suggestions.

    Raises AIServiceError for missing credentials, network failures,
    HTTP errors or invalid response payloads.
    """
    api_key = (api_key or "").strip()
    if not api_key:
        raise AIServiceError("No API key provided. Enter one in the sidebar to enable AI analysis.")

    trimmed_content = content.strip()[:MAX_CONTENT_CHARS]

    payload = {
        "model": MODEL,
        "max_tokens": MAX_TOKENS,
        "system": "You are a helpful assistant that returns only valid JSON.",
        "messages": [
            {"role": "user", "content": _build_prompt(trimmed_content)},
        ],
    }
    headers = {
        "x-api-key": api_key,
        "anthropic-version": ANTHROPIC_VERSION,
        "content-type": "application/json",
    }

    try:
        response = requests.post(
            ANTHROPIC_URL,
            headers=headers,
            json=payload,
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
    except requests.Timeout as error:
        logger.warning("AI request timed out")
        raise AIServiceError("The AI request timed out. Please try again.") from error
    except requests.RequestException as error:
        logger.warning("AI network error: %s", error)
        raise AIServiceError("Network error while contacting the AI service.") from error

    if response.status_code != 200:
        logger.warning("AI service returned HTTP %s", response.status_code)
        raise AIServiceError(
            f"The AI service returned an error (status {response.status_code})."
        )

    try:
        body = response.json()
        text_parts = [
            block["text"]
            for block in body.get("content", [])
            if block.get("type") == "text"
        ]
        if not text_parts:
            raise ValueError("The AI response contained no text content.")
        data = _extract_json("".join(text_parts))
    except (ValueError, KeyError) as error:
        logger.warning("Could not parse AI response: %s", error)
        raise AIServiceError("The AI response could not be understood.") from error

    try:
        return ArticleSuggestions.model_validate(data)
    except ValidationError as error:
        logger.warning("AI response failed schema validation: %s", error)
        raise AIServiceError("The AI response did not match the expected format.") from error


def was_content_truncated(content: str) -> bool:
    """Return True when the given content is longer than the analysis limit."""
    return len(content.strip()) > MAX_CONTENT_CHARS
