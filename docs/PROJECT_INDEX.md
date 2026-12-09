# 项目全局导航索引（PROJECT_INDEX）

> **本地离线 RAG 检索**：本仓库内置轻量混合检索工具（`tools/rag/rag.py`，基于 SQLite FTS5 BM25 + TF-IDF 余弦相似度 RRF 融合，零外部 API 依赖），可毫秒级精准检索文档、SQL DDL、Mermaid 图表与前后端代码。
>
> 常用命令：
> - 构建/更新索引：`python tools/rag/rag.py build`
> - 混合检索：`python tools/rag/rag.py query "关键词或问题" --top 6`
> - 按来源过滤：`python tools/rag/rag.py query "attendance_records" --source code --top 5`
> - 精确查看切片：`python tools/rag/rag.py get <chunk_id>`
> - 查看统计信息：`python tools/rag/rag.py status`

## 仓库目录结构

| 路径 | 职责说明 |
| --- | --- |
| `docs/PROJECT_INDEX.md` | 本文件：项目全局目录与 RAG 检索入口 |
| `docs/design/` | 严谨化工程设计文档（需求架构、CD01~CD08 编码规范、数据字典、MySQL 8.0 18 表 DDL） |
| `diagrams/mermaid/` | 6 套统一规范 Mermaid 图表源码（组织角色/业务流程/DFD/架构/逻辑闭环/3NF E-R） |
| `diagrams/drawio/` | 6 套可编辑 Draw.io (`.drawio`) 规范图表源码 |
| `diagrams/rendered/` | 2x 高清 PNG 图表（用于文档与 README 展示） |
| `backend/` | Python 3.12 + FastAPI + SQLAlchemy 2.0 + Alembic + MySQL 8.0 后端服务 |
| `frontend/` | React 18 + Vite 5 + TypeScript + Tailwind CSS + ECharts 前端 WebUI |
| `docker/` | MySQL 8.0 + FastAPI + Nginx 全栈 Docker Compose 容器编排 |
| `scripts/` | Windows 本地一键启动脚本（`start_dev.ps1`） |
| `tools/` | 本地离线混合检索 RAG 引擎（`tools/rag/rag.py`）与统一图表生成脚本 |
| `tests/` | 设计一致性校验、安全脱敏扫描、数据库/API/并发压测与 E2E 冒烟测试 |
