import sqlite3
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path

import pytest

from mistake_review import storage
from mistake_review.mistakes import MistakeManager
from mistake_review.models import Content, MasteryLevel
from mistake_review.review import ReviewManager

ITEM = Content(
    subject="数学",
    question="1+1",
    correct_answer="2",
    wrong_answer="3",
    explanation="加法",
    tags=("计算",),
)


@pytest.fixture
def manager(tmp_path: Path) -> MistakeManager:
    return MistakeManager(tmp_path / "review.db")


def test_queue(manager: MistakeManager) -> None:
    reviews = ReviewManager(manager.path)
    day = date(2025, 1, 10)
    items = [manager.add(ITEM) for _ in range(4)]
    assert reviews.list_due() == items
    today, late, same, future = [
        reviews.submit(item.id, "不会", day - timedelta(days=offset))
        for item, offset in zip(items, (1, 4, 1, 0), strict=True)
    ]
    assert reviews.list_due(day) == [late, today, same]
    assert reviews.list_due(day + timedelta(days=1)) == [late, today, same, future]


@pytest.mark.parametrize(
    ("rating", "start", "due"),
    [
        ("不会", date(2024, 2, 28), date(2024, 2, 29)),
        ("模糊", date(2025, 4, 29), date(2025, 5, 2)),
        ("掌握", date(2025, 12, 28), date(2026, 1, 4)),
    ],
)
def test_schedule(manager: MistakeManager, rating: str, start: date, due: date) -> None:
    item = manager.add(ITEM)
    with storage.connect(manager.path) as db:
        db.execute("UPDATE mistakes SET updated_at = ?", ("2000-01-01T00:00:00+00:00",))
    result = ReviewManager(manager.path).submit(item.id, rating, start)
    assert result.updated_at >= item.created_at
    assert result == replace(
        item,
        mastery_level=rating,
        review_count=1,
        next_review_date=due,
        updated_at=result.updated_at,
    )
    assert MistakeManager(manager.path).get(item.id) == result


def test_repeat(manager: MistakeManager) -> None:
    item = manager.add(ITEM)
    reviews = ReviewManager(manager.path)
    today = date.today()
    first = reviews.submit(item.id, MasteryLevel.MASTERED)
    assert today <= first.next_review_date - timedelta(days=7) <= date.today()
    second = reviews.submit(item.id, "模糊", first.next_review_date)
    assert second.review_count == 2
    assert second.mastery_level == "模糊"
    assert second.next_review_date == first.next_review_date + timedelta(days=3)
    assert manager.get(item.id) == second


def test_rejected_reviews(manager: MistakeManager) -> None:
    reviews = ReviewManager(manager.path)
    item = manager.add(ITEM)
    for rating in ("未复习", "错误", " ", None):
        with pytest.raises(ValueError, match="评价"):
            reviews.submit(item.id, rating)
    with pytest.raises(LookupError):
        reviews.submit(99, "不会")
    assert manager.list_all() == [item]


def test_failed_write_rolls_back(manager: MistakeManager) -> None:
    item = manager.add(ITEM)
    with storage.connect(manager.path) as db:
        db.execute("""
            CREATE TRIGGER reject_review AFTER UPDATE OF review_count ON mistakes
            BEGIN SELECT RAISE(FAIL, 'review failed'); END
        """)
    with pytest.raises(sqlite3.IntegrityError, match="review failed"):
        ReviewManager(manager.path).submit(item.id, "掌握")
    assert manager.get(item.id) == item
