import sqlite3
from pathlib import Path

import pytest

from mistake_review import storage
from mistake_review.models import Content

ITEM = Content(subject="数学", question="1+1", correct_answer="2")


def test_initialize_and_reopen(tmp_path: Path) -> None:
    path = tmp_path / "nested" / "test.db"
    assert not path.exists()
    with storage.connect(path) as db:
        storage.initialize(db)
        assert storage.fetch_all(db) == []
        saved = storage.insert(db, ITEM)
    with pytest.raises(sqlite3.ProgrammingError):
        db.execute("SELECT 1")
    with storage.connect(path) as db:
        storage.initialize(db)
        assert storage.fetch(db, saved.id) == saved
        assert storage.fetch_all(db) == [saved]


def test_rollback(tmp_path: Path) -> None:
    path = tmp_path / "test.db"
    with storage.connect(path) as db:
        storage.initialize(db)
        original = storage.insert(db, ITEM)
    with pytest.raises(sqlite3.IntegrityError):
        with storage.connect(path) as db:
            storage.insert(db, ITEM)
            db.execute("UPDATE mistakes SET review_count = -1")
    with storage.connect(path) as db:
        assert storage.fetch_all(db) == [original]


def test_isolation(tmp_path: Path) -> None:
    with (
        storage.connect(tmp_path / "a.db") as first,
        storage.connect(tmp_path / "b.db") as second,
    ):
        storage.initialize(first)
        storage.initialize(second)
        saved = storage.insert(first, ITEM)
        assert storage.fetch(first, saved.id) == saved
        assert storage.fetch(second, saved.id) is None
