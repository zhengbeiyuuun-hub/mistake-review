"""Read-only statistics from one snapshot of the mistake list."""

from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date

from .mistakes import MistakeManager
from .models import MasteryLevel, Mistake


@dataclass(frozen=True)
class Stats:
    """Counts and mastery percentage (0 to 100)."""

    total: int
    unreviewed: int
    unknown: int
    uncertain: int
    mastered: int
    due: int
    review_count: int

    @property
    def mastery_rate(self) -> float:
        return round(100 * self.mastered / self.total, 2) if self.total else 0.0


def _counts(items: list[Mistake], on: date) -> Stats:
    levels = Counter(item.mastery_level for item in items)
    return Stats(
        total=len(items),
        unreviewed=levels[MasteryLevel.UNREVIEWED],
        unknown=levels[MasteryLevel.UNKNOWN],
        uncertain=levels[MasteryLevel.UNCERTAIN],
        mastered=levels[MasteryLevel.MASTERED],
        due=sum(item.next_review_date <= on for item in items),
        review_count=sum(item.review_count for item in items),
    )


def statistics(
    manager: MistakeManager, on: date | None = None
) -> tuple[Stats, dict[str, Stats]]:
    """Return overall and sorted per-subject counts, including reviews due through on."""
    day = on or date.today()
    items = manager.list_all()
    groups: dict[str, list[Mistake]] = defaultdict(list)
    for item in items:
        groups[item.subject].append(item)
    return _counts(items, day), {
        key: _counts(groups[key], day) for key in sorted(groups)
    }
