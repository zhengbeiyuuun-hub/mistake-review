from dataclasses import replace
from datetime import date
from pathlib import Path

import pytest

from mistake_review import storage
from mistake_review.mistakes import MistakeManager
from mistake_review.models import Content

ITEM = Content(subject=" 数学 ", question=" 1+1 ", correct_answer=" 2 ")


@pytest.fixture
def manager(tmp_path: Path) -> MistakeManager:
    return MistakeManager(tmp_path / "test.db")


def test_defaults(manager: MistakeManager) -> None:
    today = date.today()
    item = manager.add(ITEM)
    assert isinstance(item.id, int) and item.id > 0
    assert (item.subject, item.question, item.correct_answer) == ("数学", "1+1", "2")
    assert (item.wrong_answer, item.explanation, item.tags) == ("", "", ())
    assert (item.mastery_level, item.review_count) == ("未复习", 0)
    assert today <= item.next_review_date <= date.today()
    assert item.created_at.utcoffset() is not None
    assert item.created_at == item.updated_at
    assert manager.get(item.id) == item


def test_round_trip_and_delete(manager: MistakeManager) -> None:
    first = manager.add(ITEM)
    content = Content(
        subject="数据库",
        question="小明'); DROP TABLE mistakes; --",
        wrong_answer="O'Reilly",
        correct_answer="参数化 SQL ?",
        explanation='引号 "与"\n换行',
        tags=("中文,标点", 'a"b', "🌟", "a\\b"),
    )
    second = manager.add(content)
    assert second.id > first.id
    assert manager.list_all() == [first, second]
    saved = manager.get(second.id)
    assert saved.question == content.question
    assert saved.wrong_answer == content.wrong_answer
    assert saved.explanation == content.explanation
    assert saved.tags == content.tags
    manager.delete(first.id)
    assert manager.list_all() == [second]
    with pytest.raises(LookupError):
        manager.get(first.id)


def test_edit_preserves_progress(manager: MistakeManager) -> None:
    item = manager.add(ITEM)
    with storage.connect(manager.path) as db:
        db.execute(
            """UPDATE mistakes SET mastery_level = ?, review_count = ?,
               next_review_date = ? WHERE id = ?""",
            ("掌握", 4, "2030-06-01", item.id),
        )
    before = manager.get(item.id)
    edited = Content(
        subject=" 英语 ",
        question=" cat ",
        correct_answer=" 猫 ",
        wrong_answer="狗",
        explanation="名词",
        tags=("单词",),
    )
    result = manager.update(item.id, edited)
    assert result.updated_at >= before.updated_at
    assert result == replace(
        before,
        subject="英语",
        question="cat",
        correct_answer="猫",
        wrong_answer="狗",
        explanation="名词",
        tags=("单词",),
        updated_at=result.updated_at,
    )
    assert manager.get(item.id) == result


@pytest.mark.parametrize("field", ["subject", "question", "correct_answer"])
def test_blank(manager: MistakeManager, field: str) -> None:
    item = manager.add(ITEM)
    invalid = replace(ITEM, **{field: " \t\n　"})
    with pytest.raises(ValueError, match=field):
        manager.add(invalid)
    with pytest.raises(ValueError, match=field):
        manager.update(item.id, invalid)
    assert manager.list_all() == [item]


def test_invalid_types(manager: MistakeManager) -> None:
    with pytest.raises(ValueError):
        manager.add(replace(ITEM, tags="数学"))
    with pytest.raises(ValueError):
        manager.add(replace(ITEM, explanation=None))
    assert manager.list_all() == []


def test_missing(manager: MistakeManager) -> None:
    with pytest.raises(LookupError):
        manager.get(99)
    with pytest.raises(LookupError):
        manager.update(99, ITEM)
    with pytest.raises(LookupError):
        manager.delete(99)
    assert manager.list_all() == []


def test_filters(manager: MistakeManager) -> None:
    assert manager.list_tags() == manager.list_subjects() == []
    a = manager.add(replace(ITEM, tags=("函数", "代数", "函数")))
    b = manager.add(replace(ITEM, tags=("反函数",)))
    c = manager.add(replace(ITEM, subject="物理", tags=("函数",)))
    d = manager.add(replace(ITEM, question="求导", tags=("函数",)))
    assert manager.list_subjects() == ["数学", "物理"]
    assert manager.list_tags() == ["代数", "函数", "反函数"]
    assert manager.search() == manager.search(keyword=" \t ") == [a, b, c, d]
    assert manager.search(subject="数学") == [a, b, d]
    assert manager.search(tag="函数") == [a, c, d]
    assert manager.search(keyword="求导") == [d]
    assert manager.search(subject="数学", tag="函数", keyword=" 1+1 ") == [a]
    assert manager.search(subject="物理", tag="反函数") == []


@pytest.mark.parametrize(
    "keyword", ["SQL", "o'reilly", "参数", "wHeRe", "%", "_", "🌟"]
)
def test_literal_search(manager: MistakeManager, keyword: str) -> None:
    manager.add(ITEM)
    item = manager.add(
        Content(
            subject="数据库",
            question="Sql %_",
            wrong_answer="O'Reilly",
            correct_answer="参数",
            explanation="WHERE 🌟",
            tags=('a,"b',),
        )
    )
    assert manager.search(keyword=keyword) == [item]
    assert manager.search(tag='a,"b') == [item]
    assert manager.search(keyword="' OR 1=1 --") == []
