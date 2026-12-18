from datetime import datetime

from pydantic import BaseModel, Field


class Article(BaseModel):
    """An article stored in the knowledge bank."""

    id: int | None = None
    title: str = Field(min_length=1, max_length=200)
    content: str = Field(min_length=1)
    category: str = ""
    tags: list[str] = []
    source: str = ""
    created_at: datetime | None = None
    updated_at: datetime | None = None
