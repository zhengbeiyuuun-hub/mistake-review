# Mistake Review

《开源软件开发与技术》课程项目，目标是用 Python、Streamlit 和 SQLite 构建本地错题管理与复习工具。
项目处于初始化阶段，目前仅提供开发环境和基础测试，尚无可运行的复习界面。

## 计划功能

- 新增、查看、编辑和删除错题。
- 按科目和知识点标签分类，支持关键词检索。
- 根据掌握程度，将下次复习安排在 1、3 或 7 天后。
- 统计错题总数、掌握率和待复习数量。
- 批量导入 CSV，导出 Markdown 复习笔记。

## 环境准备

安装 Python 3.12 或更高版本及 uv。项目默认选择 Python 3.12，SQLite 使用标准库 sqlite3。
在项目根目录运行以下命令，按锁文件同步虚拟环境并检查安装结果。

```powershell
uv sync --locked
uv run python --version
uv run pytest -q
uv run ruff check .
uv run ruff format --check .
```

如需启用本地提交前检查，运行 `uv run pre-commit install`。
个人学习资料请放在 data/、imports/、exports/ 或 notes/ 下。

## 许可证

[MIT](LICENSE)
