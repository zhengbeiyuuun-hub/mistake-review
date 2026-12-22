"""Transactional CSV input and read-only Markdown output."""

import csv
import html
import re
import sqlite3
from collections.abc import Iterable
from itertools import chain, groupby
from pathlib import Path
from typing import TextIO

from . import storage
from .mistakes import MistakeManager, validate_content
from .models import Content, Mistake

_REQUIRED = {"subject", "question", "correct_answer"}
_ALLOWED = _REQUIRED | {"wrong_answer", "explanation", "tags"}


def _parse(stream: TextIO) -> list[tuple[int, Content]]:
    first = next(stream, "").removeprefix("\ufeff")
    reader = csv.reader(chain([first], stream), strict=True)
    records = []
    try:
        header = next(reader)
        if len(header) != len(set(header)) or not _REQUIRED <= set(header) <= _ALLOWED:
            raise ValueError(
                "第 1 行表头无效，须包含 subject、question、correct_answer，禁止重复或未知列"
            )
        for row in reader:
            if not row:
                continue
            if len(row) != len(header):
                raise ValueError(f"第 {reader.line_num} 行字段数量与表头不符")
            fields = dict(zip(header, row, strict=True))
            tags = tuple(
                t.strip() for t in fields.pop("tags", "").split(";") if t.strip()
            )
            try:
                content = validate_content(Content(**fields, tags=tags))
            except ValueError as exc:
                raise ValueError(f"第 {reader.line_num} 行：{exc}") from exc
            records.append((reader.line_num, content))
    except csv.Error as exc:
        raise ValueError(f"第 {reader.line_num} 行 CSV 格式错误：{exc}") from exc
    return records


def import_csv(manager: MistakeManager, source: str | Path | TextIO) -> int:
    """Validate all rows before one transaction. Keep duplicates and caller-owned streams."""
    if isinstance(source, (str, Path)):
        with open(source, encoding="utf-8-sig", newline="") as stream:
            records = _parse(stream)
    else:
        records = _parse(source)
    with storage.connect(manager.path) as db:
        for line, content in records:
            try:
                storage.insert(db, content)
            except sqlite3.Error as exc:
                exc.add_note(f"CSV 第 {line} 行写入失败")
                raise
    return len(records)


def _heading(subject: str) -> str:
    text = " ".join(subject.splitlines())
    return re.sub(
        r"([\\\x60*_{}\[\]()#+.!|~-])", r"\\\1", html.escape(text, quote=False)
    )


def export_markdown(items: Iterable[Mistake]) -> str:
    """Render manager.list_all() or any selection. Indented blocks preserve literal text."""
    ordered = sorted(items, key=lambda item: (item.subject, item.id))
    lines = ["# 错题复习笔记", ""]
    for subject, group in groupby(ordered, key=lambda item: item.subject):
        lines.extend([f"## {_heading(subject)}", ""])
        for item in group:
            lines.extend([f"### 错题 {item.id}", ""])
            for label, value in (
                ("题目", item.question),
                ("错误答案", item.wrong_answer),
                ("正确答案", item.correct_answer),
                ("解析", item.explanation),
                ("知识点标签", "、".join(item.tags)),
                ("掌握程度", item.mastery_level),
                ("下次复习日期", item.next_review_date.isoformat()),
            ):
                lines.extend([f"**{label}**", ""])
                lines.extend(
                    "    " + line if line else ""
                    for line in (value or "—").splitlines()
                )
                lines.append("")
    return "\n".join(lines)
