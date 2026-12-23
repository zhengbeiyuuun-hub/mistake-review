from datetime import date, timedelta
from pathlib import Path

from mistake_review.mistakes import MistakeManager
from mistake_review.models import Content
from mistake_review.review import ReviewManager
from mistake_review.stats import Stats, statistics


def test_empty(tmp_path: Path) -> None:
    total, subjects = statistics(MistakeManager(tmp_path / "empty.db"))
    assert total == Stats(0, 0, 0, 0, 0, 0, 0)
    assert total.mastery_rate == 0
    assert subjects == {}


def test_statistics(tmp_path: Path) -> None:
    manager = MistakeManager(tmp_path / "stats.db")
    reviews = ReviewManager(manager.path)
    ids = [
        manager.add(Content(subject=s, question="Q", correct_answer="A")).id
        for s in ("英语", "数学", "数学", "数学")
    ]
    day = date(2030, 1, 5)
    reviews.submit(ids[1], "不会", day - timedelta(days=2))
    reviews.submit(ids[2], "模糊", day - timedelta(days=3))
    reviews.submit(ids[3], "不会", day - timedelta(days=1))
    reviews.submit(ids[3], "掌握", day)
    before = manager.list_all()
    total, subjects = statistics(manager, day)
    assert list(subjects) == ["数学", "英语"]
    assert subjects["数学"] == Stats(3, 0, 1, 1, 1, 2, 4)
    assert subjects["数学"].mastery_rate == 33.33
    assert subjects["英语"].unreviewed == 1
    assert total == Stats(4, 1, 1, 1, 1, len(reviews.list_due(day)), 4)
    assert total.mastery_rate == 25
    assert statistics(manager)[0].due == len(reviews.list_due())
    assert manager.list_all() == before
    manager.delete(ids[3])
    updated, groups = statistics(manager, day)
    assert updated.total == 3 and updated.review_count == 2
    assert groups["数学"] == Stats(2, 0, 1, 1, 0, 2, 2)
    assert updated.mastery_rate == 0
    manager.delete(ids[0])
    assert list(statistics(manager, day)[1]) == ["数学"]
