import sqlite3
from datetime import date
from io import StringIO
from pathlib import Path

import pytest

from mistake_review import storage
from mistake_review.mistakes import MistakeManager
from mistake_review.review import ReviewManager
from mistake_review.transfer import export_markdown, import_csv

HEADER = "subject,question,correct_answer\n"
ROW = "数学,1+1,2\n"


@pytest.fixture
def manager(tmp_path: Path) -> MistakeManager:
    return MistakeManager(tmp_path / "test.db")


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig"])
def test_file(manager: MistakeManager, tmp_path: Path, encoding: str) -> None:
    source = tmp_path / "input.csv"
    source.write_text(
        "subject,question,wrong_answer,correct_answer,explanation,tags\n"
        ' 数学 ,"求""和"",多少",3, 2 ,"第一行\n第二行",加法; 计算;;\n'
        "英语,cat,,猫,,\n",
        encoding=encoding,
        newline="",
    )
    today = date.today()
    assert import_csv(manager, source) == 2
    a, b = manager.list_all()
    assert a.subject == "数学" and a.question == '求"和",多少'
    assert (a.wrong_answer, a.correct_answer) == ("3", "2")
    assert a.explanation == "第一行\n第二行"
    assert a.tags == ("加法", "计算")
    assert b.tags == ()
    assert ReviewManager(manager.path).list_due() == [a, b]
    for item in (a, b):
        assert today <= item.next_review_date <= date.today()
        assert (item.mastery_level, item.review_count) == ("未复习", 0)


def test_stream_and_duplicates(manager: MistakeManager) -> None:
    assert import_csv(manager, StringIO(HEADER)) == 0
    stream = StringIO('\ufeff"subject",question,correct_answer\n\n' + ROW * 2)
    assert import_csv(manager, stream) == 2
    assert not stream.closed
    a, b = manager.list_all()
    assert a.id != b.id and a.question == b.question == "1+1"
    assert (a.tags, a.wrong_answer, a.explanation) == ((), "", "")


@pytest.mark.parametrize(
    "text",
    [
        "",
        "subject,question\n",
        "subject,subject,question,correct_answer\n",
        "subject,question,correct_answer,id\n",
        "subject,question,correct_answer,review_count\n",
    ],
)
def test_headers(manager: MistakeManager, text: str) -> None:
    with pytest.raises(ValueError, match="表头"):
        import_csv(manager, StringIO(text))
    assert manager.list_all() == []


@pytest.mark.parametrize(
    "bad", [" ,Q,A", "数学, ,A", "数学,Q,", "数学,Q", "数学,Q,A,B", '数学,"Q,A']
)
def test_validation(manager: MistakeManager, bad: str) -> None:
    import_csv(manager, StringIO(HEADER + ROW))
    before = manager.list_all()
    with pytest.raises(ValueError, match="第 3 行"):
        import_csv(manager, StringIO(HEADER + ROW + bad))
    assert manager.list_all() == before


def test_rollback(manager: MistakeManager) -> None:
    import_csv(manager, StringIO(HEADER + ROW))
    before = manager.list_all()
    with storage.connect(manager.path) as db:
        db.execute("""CREATE TRIGGER fail BEFORE INSERT ON mistakes
            WHEN NEW.question = 'bad' BEGIN SELECT RAISE(FAIL,'failed'); END""")
    with pytest.raises(sqlite3.IntegrityError, match="failed") as exc:
        import_csv(manager, StringIO(HEADER + ROW + "数学,bad,A"))
    assert "第 3 行" in exc.value.__notes__[0]
    assert manager.list_all() == before


def test_markdown(manager: MistakeManager) -> None:
    assert export_markdown([]) == "# 错题复习笔记\n"
    import_csv(
        manager,
        StringIO(
            "subject,question,correct_answer,wrong_answer,explanation,tags\n"
            '英语,cat,猫,狗,名词,单词;动物\n数学*,3,三,,,\n数学*,"# 标题\n**内容** <b>",四,,,\n'
        ),
    )
    ReviewManager(manager.path).submit(1, "掌握", date(2025, 1, 1))
    before = manager.list_all()
    notes = export_markdown(reversed(before))
    assert notes.count("## 数学\\*") == 1
    assert (
        notes.index("### 错题 2") < notes.index("### 错题 3") < notes.index("## 英语")
    )
    assert "    # 标题\n    **内容** <b>" in notes
    one = export_markdown(before[:1])
    for text in ("英语", "cat", "猫", "狗", "名词", "单词、动物", "掌握", "2025-01-08"):
        assert text in one
    assert "数学" not in one
    assert manager.list_all() == before
