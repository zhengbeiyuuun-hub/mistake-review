"""SQLite persistence. Use one connection context per transaction."""

import json
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from datetime import date, datetime
from pathlib import Path

from .models import Content, Mistake

DEFAULT_DB = Path("data/mistakes.sqlite3")


@contextmanager
def connect(path: Path | str = DEFAULT_DB) -> Iterator[sqlite3.Connection]:
    """Create parent directories, commit on success, roll back on error and close."""
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path, autocommit=False)) as db:
        db.row_factory = sqlite3.Row
        with db:
            yield db


def initialize(db: sqlite3.Connection) -> None:
    """Create the table if missing, preserving existing records."""
    db.execute("""
        CREATE TABLE IF NOT EXISTS mistakes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            subject TEXT NOT NULL,
            question TEXT NOT NULL,
            correct_answer TEXT NOT NULL,
            wrong_answer TEXT NOT NULL DEFAULT '',
            explanation TEXT NOT NULL DEFAULT '',
            tags TEXT NOT NULL DEFAULT '[]',
            mastery_level TEXT NOT NULL DEFAULT '未复习',
            review_count INTEGER NOT NULL DEFAULT 0 CHECK (review_count >= 0),
            next_review_date TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
    """)


def _decode(row: sqlite3.Row) -> Mistake:
    fields = dict(row)
    fields["tags"] = tuple(json.loads(row["tags"]))
    fields["next_review_date"] = date.fromisoformat(row["next_review_date"])
    for key in ("created_at", "updated_at"):
        fields[key] = datetime.fromisoformat(row[key])
    return Mistake(**fields)


def _values(content: Content) -> tuple[str, ...]:
    return (
        content.subject,
        content.question,
        content.correct_answer,
        content.wrong_answer,
        content.explanation,
        json.dumps(content.tags, ensure_ascii=False),
    )


def insert(db: sqlite3.Connection, content: Content) -> Mistake:
    """Insert validated content, due today in local time."""
    now = datetime.now().astimezone()
    row = db.execute(
        """
        INSERT INTO mistakes (subject, question, correct_answer, wrong_answer,
            explanation, tags, next_review_date, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?) RETURNING *
        """,
        (*_values(content), now.date().isoformat(), now.isoformat(), now.isoformat()),
    ).fetchone()
    return _decode(row)


def fetch(db: sqlite3.Connection, mistake_id: int) -> Mistake | None:
    """Return the matching record or None."""
    row = db.execute("SELECT * FROM mistakes WHERE id = ?", (mistake_id,)).fetchone()
    return _decode(row) if row else None


def fetch_all(db: sqlite3.Connection) -> list[Mistake]:
    """Read all records in ascending ID order."""
    return [_decode(row) for row in db.execute("SELECT * FROM mistakes ORDER BY id")]


def update(db: sqlite3.Connection, mistake_id: int, content: Content) -> Mistake | None:
    """Replace editable fields only, returning None for a missing record."""
    row = db.execute(
        """
        UPDATE mistakes SET subject = ?, question = ?, correct_answer = ?,
            wrong_answer = ?, explanation = ?, tags = ?, updated_at = ?
        WHERE id = ? RETURNING *
        """,
        (*_values(content), datetime.now().astimezone().isoformat(), mistake_id),
    ).fetchone()
    return _decode(row) if row else None


def delete(db: sqlite3.Connection, mistake_id: int) -> bool:
    """Return whether a record was removed."""
    return db.execute("DELETE FROM mistakes WHERE id = ?", (mistake_id,)).rowcount == 1
