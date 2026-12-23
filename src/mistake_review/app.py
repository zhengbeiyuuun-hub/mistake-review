"""Local Streamlit interface for Mistake Review."""

import os
import sqlite3
from io import StringIO

import streamlit as st

from mistake_review.mistakes import MistakeManager
from mistake_review.models import Content, Mistake
from mistake_review.review import ReviewManager
from mistake_review.stats import statistics
from mistake_review.storage import DEFAULT_DB
from mistake_review.transfer import export_markdown, import_csv

PAGES = ("学习首页", "错题管理", "错题复习", "学习统计", "数据管理")
TEMPLATE = (
    "subject,question,wrong_answer,correct_answer,explanation,tags\r\n"
    "数学,1+1 等于多少？,3,2,两个一相加,加法;计算\r\n"
)


def refresh(message: str) -> None:
    st.session_state.notice = message
    st.rerun()


def overview(manager: MistakeManager, detailed: bool) -> None:
    total, subjects = statistics(manager)
    if not detailed:
        st.caption(
            "在「错题管理」记录错题，到「错题复习」完成今日任务。数据保存在本机。"
        )
    metrics = [
        ("错题总数", total.total),
        ("待复习（含逾期）", total.due),
        ("已掌握", total.mastered),
        ("掌握率", f"{total.mastery_rate:.2f}%"),
    ]
    if detailed:
        metrics.append(("累计复习次数", total.review_count))
    for col, (label, value) in zip(st.columns(len(metrics)), metrics, strict=True):
        col.metric(label, value, border=True)
    if not total.total:
        st.info("还没有错题。请到「错题管理」新增一道题，或在「数据管理」导入 CSV。")
    elif not total.due:
        st.success("今天的复习任务已完成。")
    st.subheader("掌握程度分布")
    levels = {
        "未复习": total.unreviewed,
        "不会": total.unknown,
        "模糊": total.uncertain,
        "掌握": total.mastered,
    }
    st.caption("　 · 　".join(f"{name} {count} 题" for name, count in levels.items()))
    if not subjects:
        return
    rows = [
        {
            "科目": name,
            "错题总数": s.total,
            "已掌握": s.mastered,
            "掌握率": f"{s.mastery_rate:.2f}%",
            "待复习": s.due,
        }
        for name, s in subjects.items()
    ]
    if detailed:
        left, right = st.columns(2)
        left.bar_chart(
            {"程度": list(levels), "题数": list(levels.values())},
            x="程度",
            y="题数",
            color="#167D78",
        )
        right.bar_chart(rows, x="科目", y="错题总数", color="#5066B0")
    st.subheader("各科目学习情况")
    st.dataframe(rows, hide_index=True, width="stretch")


def editor(manager: MistakeManager, item: Mistake | None = None) -> None:
    current = item or Content(subject="", question="", correct_answer="")
    token = (
        f"edit-{item.id}-{item.updated_at}"
        if item
        else f"add-{st.session_state.get('added', 0)}"
    )
    with st.form(token):
        left, right = st.columns(2)
        subject = left.text_input("科目（必填）", current.subject)
        tags = right.text_input("知识点标签（英文分号分隔）", ";".join(current.tags))
        question = st.text_area("题目（必填）", current.question)
        left, right = st.columns(2)
        wrong = left.text_area("错误答案", current.wrong_answer)
        correct = right.text_area("正确答案（必填）", current.correct_answer)
        explanation = st.text_area("解析", current.explanation)
        if not st.form_submit_button(
            "保存修改" if item else "新增错题", type="primary"
        ):
            return
    content = Content(
        subject=subject,
        question=question,
        wrong_answer=wrong,
        correct_answer=correct,
        explanation=explanation,
        tags=current.tags
        if tags == ";".join(current.tags)
        else tuple(t.strip() for t in tags.split(";") if t.strip()),
    )
    if item:
        manager.update(item.id, content)
        refresh("修改已保存，复习进度已保留。")
    else:
        saved = manager.add(content)
        st.session_state.added = saved.id
        refresh(f"已新增错题 #{saved.id}，今天即可复习。")


def question_card(item: Mistake) -> None:
    st.text(f"{item.subject}   /   {' · '.join(item.tags) or '暂无标签'}")
    st.markdown("**题目**")
    st.text(item.question)


def answers(item: Mistake) -> None:
    for title, value in (
        ("错误答案", item.wrong_answer),
        ("正确答案", item.correct_answer),
        ("解析", item.explanation),
    ):
        st.markdown(f"**{title}**")
        st.text(value or "—")


def manage(manager: MistakeManager) -> None:
    with st.expander("新增错题", expanded=not manager.list_subjects()):
        editor(manager)
    a, b, c = st.columns([1, 1, 2])
    subject = a.selectbox(
        "按科目", manager.list_subjects(), index=None, placeholder="全部科目"
    )
    tag = b.selectbox("按标签", manager.list_tags(), index=None, placeholder="全部标签")
    word = c.text_input("关键词", placeholder="搜索题目、答案或解析")
    results = manager.search(subject=subject, tag=tag, keyword=word)
    st.subheader(f"检索结果 · {len(results)} 题")
    if not results:
        st.info("没有匹配的错题，请调整筛选条件或新增错题。")
        return
    for item in results:
        with st.container(border=True):
            st.caption(
                f"#{item.id}　{item.mastery_level}　·　已复习 {item.review_count} 次　·　下次 {item.next_review_date}"
            )
            question_card(item)
            with st.expander("答案与解析"):
                answers(item)
            with st.expander(f"编辑错题 #{item.id}"):
                editor(manager, item)
            with st.popover(f"删除错题 #{item.id}"):
                st.warning("删除后无法恢复，确定删除这道错题吗？")
                if st.button("确认删除", key=f"delete-{item.id}"):
                    manager.delete(item.id)
                    refresh("错题已删除。")


def review(manager: MistakeManager) -> None:
    reviews = ReviewManager(manager.path)
    queue = reviews.list_due()
    st.caption(f"剩余待复习 {len(queue)} 题（含逾期）")
    if not queue:
        st.session_state.pop("revealed", None)
        st.success("今日复习已完成，明天再来吧！")
        return
    item = queue[0]
    token = f"{item.id}-{item.updated_at.isoformat()}"
    with st.container(border=True):
        question_card(item)
        if st.session_state.get("revealed") != token:
            st.session_state.pop("revealed", None)
            if not st.button("查看答案", key=f"show-{token}", type="primary"):
                return
            st.session_state.revealed = token
        st.divider()
        answers(item)
    st.subheader("这道题掌握得怎么样？")
    for col, (rating, days) in zip(
        st.columns(3), [("不会", 1), ("模糊", 3), ("掌握", 7)], strict=True
    ):
        if col.button(
            f"{rating} · {days} 天后", key=f"{token}-{rating}", width="stretch"
        ):
            updated = reviews.submit(item.id, rating)
            st.session_state.pop("revealed", None)
            refresh(f"评价已记录，下次复习日期为 {updated.next_review_date}。")


def data_page(manager: MistakeManager) -> None:
    left, right = st.columns(2, gap="large")
    with left:
        st.subheader("导入 CSV")
        st.caption("必填：subject 科目、question 题目、correct_answer 正确答案。")
        st.caption(
            "可选：wrong_answer 错误答案、explanation 解析、tags 标签。多个标签用英文分号 ; 分隔。"
        )
        st.download_button(
            "下载 CSV 示例模板", TEMPLATE.encode("utf-8-sig"), "example.csv", "text/csv"
        )
        st.info("支持 UTF-8 和 UTF-8 BOM。重复题目不会自动去重。")
        batch = st.session_state.get("batch", 0)
        upload = st.file_uploader("选择 CSV 文件", type=["csv"], key=f"csv-{batch}")
        if (
            st.button(
                "确认导入",
                key=f"import-{batch}",
                disabled=upload is None,
                type="primary",
            )
            and upload is not None
        ):
            count = import_csv(
                manager, StringIO(upload.getvalue().decode("utf-8-sig"), newline="")
            )
            st.session_state.batch = batch + 1
            refresh(f"成功导入 {count} 道错题。")
    with right:
        st.subheader("导出 Markdown 复习笔记")
        scope = st.radio("导出范围", ["全部错题", "按科目", "待复习错题"])
        if scope == "按科目":
            subject = st.selectbox("选择科目", manager.list_subjects())
            items = manager.search(subject=subject) if subject else []
        elif scope == "待复习错题":
            items = ReviewManager(manager.path).list_due()
        else:
            items = manager.list_all()
        st.caption(f"待导出 {len(items)} 题")
        st.download_button(
            "下载复习笔记",
            export_markdown(items).encode("utf-8"),
            "review.md",
            "text/markdown",
        )


def main() -> None:
    st.set_page_config(
        page_title="Mistake Review · 错题复习", page_icon="📘", layout="wide"
    )
    st.sidebar.title("📘 Mistake Review")
    page = st.sidebar.radio("学习导航", PAGES)
    st.sidebar.caption("本地错题本 · 间隔复习")
    st.title("学习首页" if page == PAGES[0] else page)
    if page != "错题复习":
        st.session_state.pop("revealed", None)
    if message := st.session_state.pop("notice", None):
        st.success(message)
    try:
        manager = MistakeManager(os.environ.get("MISTAKE_REVIEW_DB", DEFAULT_DB))
        if page in ("学习首页", "学习统计"):
            overview(manager, page == "学习统计")
        else:
            {"错题管理": manage, "错题复习": review, "数据管理": data_page}[page](
                manager
            )
    except UnicodeDecodeError:
        st.error("文件编码错误，请另存为 UTF-8 或 UTF-8 BOM。")
    except ValueError as exc:
        st.error(
            str(exc)
            .replace("subject 不能为空", "科目不能为空")
            .replace("question 不能为空", "题目不能为空")
            .replace("correct_answer 不能为空", "正确答案不能为空")
        )
    except LookupError:
        st.error("错题已不存在，请刷新页面。")
    except (sqlite3.Error, OSError) as exc:
        st.error("数据库或文件操作失败，请检查路径与权限。")
        st.text(" ".join([str(exc), *getattr(exc, "__notes__", [])]))


if __name__ == "__main__":
    main()
