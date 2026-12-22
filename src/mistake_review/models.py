from dataclasses import dataclass
from datetime import date, datetime


@dataclass(frozen=True, kw_only=True)
class Content:
    """Editable fields. Empty strings and an empty tuple represent omitted values."""

    subject: str
    question: str
    correct_answer: str
    wrong_answer: str = ""
    explanation: str = ""
    tags: tuple[str, ...] = ()


@dataclass(frozen=True, kw_only=True)
class Mistake(Content):
    """Persisted record with a local review date and timezone-aware timestamps."""

    id: int
    mastery_level: str
    review_count: int
    next_review_date: date
    created_at: datetime
    updated_at: datetime
