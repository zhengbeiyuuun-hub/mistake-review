"""Public CRUD API. Missing IDs raise LookupError, invalid content raises ValueError."""

from dataclasses import replace
from pathlib import Path

from . import storage
from .models import Content, Mistake


def validate_content(content: Content) -> Content:
    """Validate and normalize editable fields for both manual and CSV entry."""
    for name in ("subject", "question", "correct_answer"):
        value = getattr(content, name)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{name} 不能为空")
    if not isinstance(content.wrong_answer, str) or not isinstance(
        content.explanation, str
    ):
        raise ValueError("错误答案和解析必须为文本")
    if not isinstance(content.tags, (tuple, list)) or not all(
        isinstance(tag, str) for tag in content.tags
    ):
        raise ValueError("标签必须为字符串列表或元组")
    return replace(
        content,
        subject=content.subject.strip(),
        question=content.question.strip(),
        correct_answer=content.correct_answer.strip(),
        tags=tuple(content.tags),
    )


class MistakeManager:
    """Manage a local file database with one transaction per operation."""

    def __init__(self, path: Path | str = storage.DEFAULT_DB) -> None:
        self.path = Path(path).resolve()
        with storage.connect(self.path) as db:
            storage.initialize(db)

    def add(self, content: Content) -> Mistake:
        """Validate and save a new mistake due today."""
        with storage.connect(self.path) as db:
            return storage.insert(db, validate_content(content))

    def get(self, mistake_id: int) -> Mistake:
        """Look up one mistake by ID."""
        with storage.connect(self.path) as db:
            result = storage.fetch(db, mistake_id)
            if result is None:
                raise LookupError(mistake_id)
            return result

    def list_all(self) -> list[Mistake]:
        """List all mistakes in ascending ID order."""
        with storage.connect(self.path) as db:
            return storage.fetch_all(db)

    def list_subjects(self) -> list[str]:
        """Return unique subjects in Unicode order."""
        with storage.connect(self.path) as db:
            return storage.subjects(db)

    def list_tags(self) -> list[str]:
        """Return unique complete tags in Unicode order."""
        with storage.connect(self.path) as db:
            return storage.tags(db)

    def search(
        self,
        *,
        subject: str | None = None,
        tag: str | None = None,
        keyword: str | None = None,
    ) -> list[Mistake]:
        """Combine exact subject and tag with literal text search. Ignore blank keywords."""
        with storage.connect(self.path) as db:
            return storage.search(db, subject, tag, (keyword or "").strip())

    def update(self, mistake_id: int, content: Content) -> Mistake:
        """Replace all content fields without changing review progress."""
        with storage.connect(self.path) as db:
            result = storage.update(db, mistake_id, validate_content(content))
            if result is None:
                raise LookupError(mistake_id)
            return result

    def delete(self, mistake_id: int) -> None:
        """Delete a single mistake by ID."""
        with storage.connect(self.path) as db:
            if not storage.delete(db, mistake_id):
                raise LookupError(mistake_id)
