# 智慧课堂考勤与教学管理信息系统 (Smart Classroom Attendance)

[![CI](https://img.shields.io/badge/CI-Design%20%2B%20Pytest%20%2B%20Vite-2563eb)](#自动化测试与一致性校验)
[![Python](https://img.shields.io/badge/Backend-Python%203.12%20%2B%20FastAPI-059669)](#技术栈架构)
[![React](https://img.shields.io/badge/Frontend-React%2018%20%2B%20TypeScript%20%2B%20Tailwind-3b82f6)](#技术栈架构)
[![MySQL](https://img.shields.io/badge/Database-MySQL%208.0%20(18%203NF%20Tables)-ea580c)](#核心工程亮点)
[![Docker](https://img.shields.io/badge/Deploy-Docker%20Compose-0284c7)](#5-分钟快速启动)
[![License](https://img.shields.io/badge/License-MIT-64748b)](LICENSE)

> 一套面向高校复杂教学场景设计的全栈 Web 智慧考勤与教学管理信息系统，涵盖 **18 张规范化 3NF MySQL 8.0 数据表**、**15 秒动态 HMAC-SHA256 防代签二维码与 WebSocket 教室投影大屏**、**三维度排课冲突检测**、**面向无计算机经验用户的零 SQL Excel 预检导入/回收站/一键备份中心**以及 **Docker Compose 一键全栈部署**。

---

## 一、核心工程亮点

### 1. 面向复杂高校教学场景的 3NF 数据库架构（MySQL 8.0 · 18 张表）
- **教学班（`teaching_classes`）核心枢纽**：彻底解耦课程主数据与具体开课实例，原生支持**合班授课、一课多师（主讲/实验/助教）、跨专业公选与重修、单双周排课、临时调停补课**。
- **物理代理主键与业务编码解耦**：全库物理主键采用 `BIGINT UNSIGNED AUTO_INCREMENT`，8 类业务编码（`CD01~CD08`）采用 `UNIQUE VARCHAR` 与正则校验，杜绝 `INT` 溢出与学号前导零丢失。
- **高并发幂等防重**：`attendance_records` 设立联合唯一约束 `UNIQUE(session_id, student_id)`，百人同秒并发扫码零重复写入、零 500 报错。

### 2. 6 层防代签动态二维码引擎 + WebSocket 实时投影大屏
- **15 秒无状态 HMAC-SHA256 轮换二维码**：基于时间槽加密签名（兼容前后 1 个时间槽网络漂移），有效遏制拍照转发微信群远程代签，同时避免高频写入临时码垃圾数据。
- **多层风控与服务端权威判时**：JWT 学籍核验 → 会话状态 → HMAC 签名 / 可选 4 位课堂口令 / 可选 Haversine GPS 地理围栏 → 在册选课校验 → 并发幂等防重 → 服务器时间权威判定正常/迟到 + **同设备多学号代签风控标红**。
- **全屏投影大屏与自动收口**：WebSocket 实时播报最新签到学生与出勤率，点名结束自动核销已批课前请假并结算未签缺勤。

### 3. 面向非技术用户的“零 SQL 无门槛数据交互中心”
- **零 SQL、零手填数字外键 ID**：全部表单使用中文搜索下拉与「新学期四步开课引导向导」。
- **标准 Excel 模板下载 & 逐行中文预检导入**：模板附带实时“院系/行政班/教学班参考代码”工作表，支持直接填写中文名称或代码；上传后先干跑逐行校验返回精准行号与中文错因，确认后单事务入库并自动开通登录账号。
- **软删除回收站 + 一键备份导出**：核心档案误删可随时一键还原；无需命令行 `mysqldump`，点击即可导出**脱敏 JSON 整库快照**或 **4-Sheet 中文可读 Excel 总账簿**。

### 4. 完整业务闭环、可视化分析与工程化保障
- **请假/补签审批闭环**：学生移动端在线提交，教师批准后原子同步更新正式考勤状态并写入 `audit_logs` 全站操作审计轨迹。
- **交互图表与标准报表导出**：Python 统计聚合 + ECharts 趋势折线图/环形分布图 + 低出勤率预警名单，一键导出 3-Sheet 样式化 Excel 与内置中文字体 A4 可打印 PDF。
- **工程文档与自动化校验**：提供完整[需求与架构文档](docs/design/01_requirements_and_architecture.md)、[代码设计规范](docs/design/02_code_design_standard.md)、[数据字典](docs/design/03_data_dictionary.md)、[MySQL 8.0 DDL](docs/design/04_database_schema.sql) 与 6 套 Mermaid / Draw.io / 高清 PNG 规范图表，配套设计一致性自动化校验与本地离线混合检索 RAG 工具（`tools/rag/rag.py`）。

---

## 二、系统架构与 3NF 数据库全景

### 系统总体架构图
![系统总体架构图](diagrams/rendered/04_system_architecture.png)

### MySQL 8.0 规范化 3NF E-R 物理模型（18 张表）
![3NF ER图](diagrams/rendered/06_er_diagram_3nf.png)

> 全套 6 张高清规范图表（组织角色、四泳道业务流程、0/1 层 DFD、全栈架构、核心验证闭环、3NF E-R）及其 Mermaid / Draw.io 可编辑源码均位于 [`diagrams/`](diagrams/) 目录。

---

## 三、技术栈架构

| 层级 | 技术选型 |
| --- | --- |
| **前端 WebUI** | React 18 + Vite 5 + TypeScript + Tailwind CSS + lucide-react + ECharts |
| **后端服务** | Python 3.12 + FastAPI + SQLAlchemy 2.0 + Alembic + Pydantic v2 + WebSocket |
| **数据库** | MySQL 8.0（InnoDB, `utf8mb4_0900_ai_ci`），单元测试与本地轻量演示兼容 SQLite |
| **安全与报表** | PyJWT + bcrypt + HMAC-SHA256 动态签名 + openpyxl + ReportLab (CID 中文 PDF) + qrcode |
| **部署与 CI** | Docker Compose（MySQL 8.0 + FastAPI + Nginx）+ GitHub Actions 自动化流水线 |

---

## 四、5 分钟快速启动

### 方式 A：Docker Compose 一键全栈部署（推荐，含 MySQL 8.0）

```bash
git clone <your-repo-url>
cd smart-classroom-attendance
cp .env.example .env
docker compose -f docker/docker-compose.yml up -d --build
```

> **Windows 提示**：如项目路径含中文字符或国内网络较慢，可先设置环境变量再构建：
> ```powershell
> $env:DOCKER_BUILDKIT='0'; $env:COMPOSE_BAKE='false'
> $env:PIP_INDEX_URL='https://pypi.tuna.tsinghua.edu.cn/simple'
> $env:NPM_REGISTRY='https://registry.npmmirror.com'
> docker compose -f docker/docker-compose.yml up -d --build
> ```

启动完成后访问：
- **前端 WebUI**：`http://localhost:8080`
- **后端 OpenAPI 文档**：`http://localhost:8000/docs`

### 方式 B：Windows 本地开发一键启动脚本

```powershell
# 1. 连接 MySQL 8.0 开发（需先启动 mysql 容器：docker compose -f docker/docker-compose.yml up -d mysql）
powershell -ExecutionPolicy Bypass -File scripts/start_dev.ps1

# 2. 零配置免 Docker 秒级体验（本地 SQLite 演示库）
powershell -ExecutionPolicy Bypass -File scripts/start_dev.ps1 -UseSqlite
```

### 预置脱敏演示账号（登录页支持一键切换角色）

| 角色 | 账号 | 密码 | 核心体验功能 |
| --- | --- | --- | --- |
| **教务管理员** | `admin` | `Admin@2026` | 新学期向导、三维度排课冲突检测、Excel 预检导入、回收站、一键备份、审计日志 |
| **任课教师** | `T2021001` | `Teacher@2026` | 全屏 15 秒动态二维码投影大屏、人工修正留痕、审批请假、ECharts 预警与 Excel/PDF 导出 |
| **在校学生** | `2024010101` | `Student@2026` | 移动端 H5 扫码签到、个人考勤日历、在线请假与补签申诉 |

---

## 五、自动化测试与一致性校验

```bash
# 1. 验证编码规范、数据字典、DFD、MySQL DDL 与 Draw.io 图表 100% 一致（0 冲突）
python tests/test_design_consistency.py

# 2. 安全与隐私脱敏扫描
python tests/test_security_and_redaction.py

# 3. 数据库迁移、无门槛数据层、API 集成与多线程并发签到压测
pytest -v tests/test_phase4_database_and_datacenter.py tests/test_phase5_api_and_concurrency.py

# 4. 前端 TypeScript 严格类型校验与生产打包
cd frontend && npm run build

# 5. 本地离线 RAG 知识库索引与毫秒级检索
python tools/rag/rag.py build
python tools/rag/rag.py query "动态二维码 防代签 HMAC" --top 5
```

---

## 六、目录结构

```text
├── docs/
│   ├── PROJECT_INDEX.md                 # 项目全局导航与 RAG 检索指南
│   └── design/                          # 需求架构、CD01-CD08 编码规范、数据字典、MySQL 8.0 DDL
├── diagrams/
│   ├── mermaid/                         # 6 套统一规范 Mermaid 文本源码
│   ├── drawio/                          # 6 套可编辑 Draw.io (.drawio) 源码
│   └── rendered/                        # 2x 高清 PNG 渲染图
├── backend/                             # FastAPI + SQLAlchemy 2.0 + Alembic 后端工程
├── frontend/                            # React 18 + Vite + TypeScript + Tailwind 前端 WebUI
├── docker/                              # MySQL 8.0 + FastAPI + Nginx 全栈容器编排
├── scripts/start_dev.ps1                # Windows 本地一键启动脚本
├── tools/                               # 本地离线混合检索 RAG 引擎与统一图表生成工具
└── tests/                               # 设计一致性、安全扫描、并发压测与 E2E 冒烟套件
```

## License

[MIT License](LICENSE)
