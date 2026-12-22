"""Fixed review intervals based on the local date of each submission."""

from datetime import date, timedelta
from pathlib import Path

from . import storage
from .models import MasteryLevel, Mistake

_INTERVALS = {
    MasteryLevel.UNKNOWN: 1,
    MasteryLevel.UNCERTAIN: 3,
    MasteryLevel.MASTERED: 7,
}


class ReviewManager:
    """Use the same database path as MistakeManager."""

    def __init__(self, path: Path | str = storage.DEFAULT_DB) -> None:
        self.path = Path(path).resolve()
        with storage.connect(self.path) as db:
            storage.initialize(db)

    def list_due(self, on: date | None = None) -> list[Mistake]:
        """Return mistakes due on or before the supplied day (default today)."""
        with storage.connect(self.path) as db:
            return storage.fetch_due(db, on or date.today())

    def submit(
        self, mistake_id: int, rating: str, reviewed_on: date | None = None
    ) -> Mistake:
        """Schedule from the review day. Raise ValueError for ratings, LookupError for IDs."""
        if not isinstance(rating, str) or rating not in _INTERVALS:
            raise ValueError("复习评价必须是不会、模糊或掌握")
        level = MasteryLevel(rating)
        due = (reviewed_on or date.today()) + timedelta(days=_INTERVALS[level])
        with storage.connect(self.path) as db:
            result = storage.record_review(db, mistake_id, level, due)
            if result is None:
                raise LookupError(mistake_id)
            return result
