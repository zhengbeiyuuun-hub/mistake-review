from pathlib import Path
from sqlite3 import OperationalError
from unittest.mock import patch

import pytest
from streamlit.testing.v1 import AppTest

import mistake_review
from mistake_review import app
from mistake_review.mistakes import MistakeManager
from mistake_review.models import Content
from mistake_review.review import ReviewManager


@pytest.fixture
def manager(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> MistakeManager:
    path = tmp_path / "ui.db"
    monkeypatch.setenv("MISTAKE_REVIEW_DB", str(path))
    return MistakeManager(path)


@pytest.fixture
def ui(manager: MistakeManager) -> AppTest:
    return AppTest.from_string(
        "from mistake_review.app import main\nmain()", default_timeout=30
    ).run()


def test_launcher(manager: MistakeManager) -> None:
    with patch("streamlit.web.cli.main") as launch:
        mistake_review.main()
    args = launch.call_args.kwargs["args"]
    assert args[0] == "run" and "--server.address=127.0.0.1" in args
    # Resolve the package module before Streamlit executes the same file as
    # __main__. Coverage caches its package selection by source filename.
    assert Path(args[1]).samefile(app.__file__)
    launched = AppTest.from_file(args[1], default_timeout=30).run()
    assert not launched.exception and launched.metric[0].value == "0"


def page(ui: AppTest, name: str) -> None:
    ui.sidebar.radio[0].set_value(name).run()
    assert not ui.exception and ui.title[0].value == name


def click(ui: AppTest, label: str) -> None:
    next(b for b in ui.button if b.label == label).click().run()
    assert not ui.exception


def test_empty(ui: AppTest) -> None:
    assert not ui.exception and ui.info
    assert [m.value for m in ui.metric] == ["0", "0", "0", "0.00%"]
    page(ui, "学习统计")
    assert ui.metric[-1].value == "0" and not ui.dataframe
    page(ui, "错题复习")
    assert "完成" in ui.success[0].value
    page(ui, "数据管理")
    assert len(ui.get("download_button")) == 2
    assert ui.button[0].disabled


def test_manage(ui: AppTest, manager: MistakeManager) -> None:
    page(ui, "错题管理")
    click(ui, "新增错题")
    assert "科目不能为空" in ui.error[0].value
    ui.text_input[0].set_value("数学")
    ui.text_input[1].set_value("函数;导数")
    ui.text_area[0].set_value("求导")
    ui.text_area[2].set_value("答案")
    click(ui, "新增错题")
    item = manager.list_all()[0]
    assert item.tags == ("函数", "导数")
    ReviewManager(manager.path).submit(item.id, "掌握")
    manager.add(Content(subject="英语", question="求导", correct_answer="test"))
    ui.run()
    ui.selectbox[0].select("数学")
    ui.selectbox[1].select("函数")
    ui.text_input[2].set_value("求导").run()
    assert "1 题" in ui.subheader[0].value
    ui.text_area[4].set_value("求导改")
    click(ui, "保存修改")
    saved = manager.get(item.id)
    assert saved.question == "求导改" and saved.review_count == 1
    assert saved.mastery_level == "掌握"
    # Leaving the page without confirming must leave the record intact.
    assert ui.warning and any(b.label == "确认删除" for b in ui.button)
    page(ui, "学习首页")
    assert manager.get(item.id) == saved
    page(ui, "错题管理")
    ui.selectbox[0].select("数学").run()
    click(ui, "确认删除")
    assert len(manager.list_all()) == 1 and ui.success
    ui.text_input[2].set_value("没有这个关键词").run()
    assert ui.info and "0 题" in ui.subheader[0].value


def test_review(ui: AppTest, manager: MistakeManager) -> None:
    for q in ("一", "二"):
        manager.add(
            Content(
                subject="数学",
                question=q,
                correct_answer="秘密" + q,
                explanation="解析内容",
            )
        )
    page(ui, "错题复习")
    assert all("秘密" not in t.value for t in ui.text)
    click(ui, "查看答案")
    assert "秘密一" in [t.value for t in ui.text]
    click(ui, "掌握 · 7 天后")
    ui.run()
    assert manager.get(1).review_count == 1 and manager.get(2).review_count == 0
    assert "二" in [t.value for t in ui.text] and len(ui.button) == 1
    assert all("秘密" not in t.value and "解析内容" not in t.value for t in ui.text)
    click(ui, "查看答案")
    page(ui, "学习首页")
    page(ui, "错题复习")
    assert len(ui.button) == 1
    click(ui, "查看答案")
    click(ui, "模糊 · 3 天后")
    assert "完成" in ui.success[-1].value
    page(ui, "学习统计")
    assert [m.value for m in ui.metric] == ["2", "0", "1", "50.00%", "2"]
    assert ui.dataframe[0].value.iloc[0]["科目"] == "数学"
    page(ui, "学习首页")
    assert ui.success


def test_upload(ui: AppTest, manager: MistakeManager) -> None:
    page(ui, "数据管理")
    source = "subject,question,correct_answer\n数学,Q,A\n英语,B,C".encode("utf-8-sig")
    ui.file_uploader[0].upload("test.csv", source, "text/csv").run()
    assert not manager.list_all()
    click(ui, "确认导入")
    assert "成功导入 2" in ui.success[0].value
    ui.run()
    assert len(manager.list_all()) == 2 and ui.button[0].disabled
    ui.radio[0].set_value("按科目").run()
    assert "待导出 1 题" in [c.value for c in ui.caption]
    ui.radio[0].set_value("待复习错题").run()
    assert "待导出 2 题" in [c.value for c in ui.caption]
    ui.file_uploader[0].upload("bad.csv", b"\xff", "text/csv").run()
    click(ui, "确认导入")
    assert "编码" in ui.error[0].value and len(manager.list_all()) == 2


def test_export_selections(ui: AppTest, manager: MistakeManager) -> None:
    first = manager.add(Content(subject="数学", question="一", correct_answer="甲"))
    second = manager.add(Content(subject="英语", question="二", correct_answer="乙"))
    ReviewManager(manager.path).submit(first.id, "掌握")
    before = manager.list_all()
    with patch.object(app, "export_markdown", wraps=app.export_markdown) as render:
        page(ui, "数据管理")
        assert render.call_args.args[0] == before
        ui.radio[0].set_value("按科目").run()
        assert render.call_args.args[0] == [before[0]]
        ui.radio[0].set_value("待复习错题").run()
        assert render.call_args.args[0] == [second]
    assert not ui.exception and manager.list_all() == before


@pytest.mark.parametrize(
    ("error", "message"),
    [(LookupError(1), "不存在"), (OperationalError("locked"), "数据库")],
)
def test_failed_review(
    ui: AppTest, manager: MistakeManager, error: Exception, message: str
) -> None:
    item = manager.add(Content(subject="数学", question="一", correct_answer="甲"))
    page(ui, "错题复习")
    click(ui, "查看答案")
    with patch.object(ReviewManager, "submit", side_effect=error):
        click(ui, "不会 · 1 天后")
    assert message in ui.error[0].value
    assert manager.get(item.id) == item
    ui.run()
    click(ui, "不会 · 1 天后")
    assert manager.get(item.id).review_count == 1
