# Mistake Review · 错题管理与复习工具

Mistake Review 是《开源软件开发与技术》课程项目，适合想在本机整理练习、安排复习的学生和自学者。录入一道错题后，当天就可以尝试重做。先独立作答，再查看答案并评价掌握程度，下一次打开时就能看到哪些题该复习了。

## 功能

| 功能 | 用法 |
| --- | --- |
| 错题管理 | 新增、查看、编辑和确认删除。编辑内容保留复习进度。 |
| 分类检索 | 同时按科目、完整标签和关键词筛选。搜索题目、两种答案和解析，英文忽略大小写。 |
| 间隔复习 | 优先显示最早到期的题，同日按编号排序。不会、模糊、掌握分别安排在评价后 1、3、7 天。 |
| 学习统计 | 首页查看今日任务，统计页查看四种状态分布、累计复习次数、总体及分科目掌握率。 |
| 数据管理 | 从 CSV 批量录入，按全部、科目或待复习范围下载 Markdown 笔记。 |

## 快速启动

需要 Git、uv 和 Python 3.12 或更高版本。项目默认采用 Python 3.12。以下命令使用 PowerShell，首次同步需要获取依赖。

```powershell
git clone https://github.com/zhengbeiyuuun-hub/mistake-review.git
cd mistake-review
uv sync --locked
uv run mistake-review
```

在浏览器打开终端提示的本机地址，通常为 `http://127.0.0.1:8501`。按 Ctrl+C 停止。程序仅监听本地回环地址，默认数据库是**启动时工作目录**下的 `data/mistakes.sqlite3`。请从同一目录启动，或将环境变量 `MISTAKE_REVIEW_DB` 设为固定的数据库文件路径。

## 跟做一次复习

为避免影响已有错题，先停止服务，在项目根目录用一个新数据库重新启动。在同一天完成下面的操作。

```powershell
$env:MISTAKE_REVIEW_DB = "$PWD/data/demo-$(New-Guid).sqlite3"
uv run mistake-review
```

1. 在「错题管理」展开「新增错题」，填写下表，点击「新增错题」。
2. 选择科目 `数学`、标签 `加法`，输入关键词 `1+1`。三项条件同时满足，结果为 1 题。
3. 进入「错题复习」，先尝试作答，再点「查看答案」。选择「掌握 · 7 天后」，当天待复习降为 0。若当天是 2026-12-22，下次日期为 2026-12-29。
4. 打开「学习统计」，应看到 1 题、已掌握 1 题、掌握率 100.00%、累计复习 1 次。

| 科目 | 题目 | 错误答案 | 正确答案 | 解析 | 知识点标签 |
| --- | --- | --- | --- | --- | --- |
| 数学 | 1+1 | 3 | 2 | 两个一相加 | 加法;计算 |

将以下内容另存为 UTF-8 或 UTF-8 BOM 编码的 `example.csv`。

```csv
subject,question,wrong_answer,correct_answer,explanation,tags
英语,cat,狗,猫,名词,单词;动物
```

5. 在「数据管理」选择该文件并点「确认导入」。成功导入 1 题。回到首页，错题共 2 道，其中已掌握 1 道、待复习 1 道，掌握率 50.00%。
6. 在「数据管理」选择「待复习错题」，点「下载复习笔记」。下载的 `review.md` 只含英语题。改选「按科目」并选择数学可导出第一题，选择「全部错题」可导出两题。

CSV 必须包含 `subject`、`question`、`correct_answer`，其余三列可省略。标签用英文分号隔开。含逗号或换行的字段需用双引号包围，字段内部的双引号写成两个双引号。任一记录无效时整批不写入。**重复导入会新增记录**，不会更新旧题或恢复复习进度。

演示结束后按 Ctrl+C，再执行 `Remove-Item Env:MISTAKE_REVIEW_DB`，恢复默认路径。演示数据库仍保留在本机。

## 技术栈与目录

Python 负责业务逻辑，Streamlit 提供中文界面，标准库 sqlite3 访问 SQLite。uv 管理环境和依赖，uv_build 负责打包。

```text
src/mistake_review/
  __init__.py   命令行入口
  app.py        五个页面和会话状态
  models.py     数据类及掌握程度
  storage.py    查询、连接与事务
  mistakes.py   内容校验、增删改查与检索
  review.py     到期队列与复习评价
  stats.py      总体和科目统计
  transfer.py   CSV 导入与 Markdown 导出
tests/          pytest 与 Streamlit AppTest
pyproject.toml  依赖、构建后端与命令入口
uv.lock         锁定的依赖版本
.github/workflows/ci.yml
```

## 测试与质量检查

在项目根目录完成依赖同步后运行。测试使用独立临时数据库。

```powershell
uv run pytest -q
uv run pytest --cov=mistake_review --cov-branch --cov-report=term-missing --cov-fail-under=90
uv run ruff check .
uv run ruff format --check .
uv run pre-commit run --all-files
```

## 构建、安装与持续集成

从项目根目录构建 0.1.0 版，使用独立环境安装 Wheel。第二条命令创建的环境与项目开发环境分开。

```powershell
uv build
uv venv --python 3.12 .\build\verify
uv pip install --python .\build\verify\Scripts\python.exe .\dist\mistake_review-0.1.0-py3-none-any.whl
.\build\verify\Scripts\mistake-review.exe
```

安装环境激活后也可以直接执行 `mistake-review`。源码发行包位于 `dist/mistake_review-0.1.0.tar.gz`。

[CI 工作流](.github/workflows/ci.yml) 在 push 和 pull request 时执行测试、90% 覆盖率门槛检查、Ruff 和构建。[CI #1](https://github.com/zhengbeiyuuun-hub/mistake-review/actions/runs/51265406721) 已通过。登录 GitHub，在 [Actions](https://github.com/zhengbeiyuuun-hub/mistake-review/actions/workflows/ci.yml) 打开一次成功运行，在 **Artifacts** 下载 `mistake-review-dist`，解压可得 Wheel 和源码包。制品过期后可从相应提交重新构建。

## 限制与许可证

适合单机个人使用，没有跨设备同步。复习采用固定间隔，统计和导入会在内存中处理整批数据。Markdown 是复习笔记，无法恢复完整数据库。需要备份时，请先停止应用，再复制数据库文件。

本项目使用 [MIT 许可证](LICENSE)。
