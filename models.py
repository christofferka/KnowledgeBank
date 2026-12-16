from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class Article(BaseModel):
    """An article stored in the knowledge bank."""

    id: Optional[int] = None
    title: str = Field(min_length=1, max_length=200)
    content: str = Field(min_length=1)
    category: str = ""
    tags: List[str] = []
    source: str = ""
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
