# DocProof Agent

面向 `.docx` 长篇学术论文/报告的智能预审系统。

> 不是直接改你 Word 原文的润色工具，而是像外审专家一样帮你逐段挑错、检查格式、审查结构逻辑，最后生成可下载的审校报告。

[快速开始](#快速开始) · [功能特性](#功能特性) · [技术架构](#技术架构) · [API 文档](docs/API.md) · [部署指南](#部署)

---

## 功能特性

| 模块 | 能力 |
|------|------|
| **文档解析** | `.docx` 结构解析，识别正文/标题/公式/图题/表题/参考文献/空段等 9 种段落类型 |
| **公式保护** | 公式段自动检测（XML + 符号密度），默认跳过语言审校，不破坏原始格式 |
| **格式检查** | 基于 `academic_cn` 模板检查字体、字号、缩进、行距等硬格式 |
| **语言审校** | Mock LLM（默认，零成本）/ OpenAI 兼容真实 LLM 二选一，逐段审校学术表达 |
| **结构逻辑** | 大纲构建 → 章节摘要 → 全局逻辑审查 → 严格审稿人规则检查 → 风险校准 |
| **任务控制** | Cooperative 暂停/恢复/取消，不杀进程，当前段落处理完成后生效 |
| **安全输出** | 原始 `.docx` 永不修改，结果写入 `storage/outputs/{task_id}/` |

### 输出文件

```
{safe_original_name}_AI_review.docx     # 原文 + 审校建议附录
{safe_original_name}_AI_review_table.xlsx # 逐段对照表 + 逻辑审查 sheet
{safe_original_name}_AI_report.html     # 统计 + 结构逻辑 + 风险校准摘要
```

### 审校模式

- `combined` — 格式检查 + 语言审校 + 结构逻辑审查（默认）
- `format_only` — 仅格式检查
- `language_only` — 仅语言审校
- `strict_reviewer` — 保留占位，尚未实现

---

## 技术架构

```
前端 (Next.js + TypeScript + Tailwind CSS)
    ↓ HTTP
FastAPI (Python 3.11+)
    ↓ 异步任务
Celery Worker + Redis
    ↓ 统一 Pipeline
parse_docx → classify → format_check → language_review →
outline → summarize → global_logic_review → strict_critic →
risk_calibrate → generate_outputs (docx / xlsx / html)
    ↓ 持久化
PostgreSQL
```

### 核心设计

- **CLI / API / Worker 共用同一套 `run_review_pipeline`**，不允许各写一套逻辑
- **语言审校层与结构逻辑层独立开关**：`LLM_MOCK_MODE` vs `LOGIC_LLM_MOCK_MODE`
- **所有 LLM 失败自动 fallback**：mock → 真实 LLM → 错误记录，任务不中断
- **段落级 checkpoint**：每处理一段都检查数据库状态，支持 cooperative pause/cancel

---

## 快速开始

### 1. 克隆与配置

```bash
git clone https://github.com/your-org/docproof-agent.git
cd docproof-agent

# 复制环境变量模板
cp .env.example backend/.env
```

`.env` 默认开启 mock 模式，无需 API key 即可运行：

```dotenv
LLM_MOCK_MODE=true
LLM_PROVIDER=mock
```

如需接入真实 LLM（OpenAI / DeepSeek / 通义千问 / vLLM 等）：

```dotenv
LLM_MOCK_MODE=false
LLM_PROVIDER=openai_compatible
LLM_API_KEY=sk-xxxxxxxx
LLM_BASE_URL=https://api.openai.com/v1
LLM_MODEL=gpt-4o-mini
```

### 2. 启动基础设施

```bash
docker compose up -d postgres redis
```

### 3. 初始化数据库

```bash
cd backend
python -c "from app.db.session import engine; from app.db.base import Base; import app.db.models; Base.metadata.create_all(bind=engine)"
```

### 4. 安装依赖

```bash
cd backend
pip install -r requirements.txt

cd ../frontend
npm install
```

### 5. 启动服务

需要三个终端：

```bash
# 终端 1: FastAPI
cd backend
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# 终端 2: Celery Worker
cd backend
celery -A app.workers.celery_app worker --loglevel=info -P solo

# 终端 3: Next.js 前端
cd frontend
npm run dev
```

打开 http://localhost:3000 上传 `.docx` 开始审校。

---

## 部署

### Docker Compose（推荐）

```bash
docker compose up -d
```

### 手动部署

见 [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) 中的部署章节。

---

## 项目结构

```
docproof-agent/
  docker-compose.yml
  .env.example
  CLAUDE.md              # 项目工程约束（最高优先级）
  docs/                  # PRD / ARCHITECTURE / API / DATA_CONTRACTS / PIPELINE
  storage/
    uploads/
    outputs/
  backend/
    app/
      main.py
      core/              # config, enums, exceptions
      api/routes/        # health, files, tasks, downloads
      db/                # models, session (SQLAlchemy 2.0)
      schemas/           # Pydantic models
      services/
        llm/             # mock_client, openai_client, openai_logic_client, factory
        output/          # docx / xlsx / html generators
        pipeline.py      # 统一入口
        ...              # parser, classifier, format engine, logic review, etc.
      workers/           # Celery app + tasks
    tests/               # 313 个测试
    requirements.txt
  frontend/
    app/                 # Next.js App Router
    components/          # FileUpload, TaskProgress, ResultTabs, etc.
    lib/api.ts
    types/api.ts
```

---

## 测试

```bash
# 后端全量测试（313 个）
cd backend
pytest tests -q

# 真实 LLM 连通性测试
python test_llm_connection.py

# 前端构建
cd ../frontend
npm run build
```

---

## 状态机

```
created → queued → parsing → classifying → checking_format
                 → reviewing_language → generating_outputs
                 → completed / failed / cancelled

任意可暂停阶段 ──pause──► paused ──resume──► previous_status
任意非终态 ──cancel──► cancelled
```

- 暂停/取消为 cooperative 模式：worker 在当前段落处理完成后响应
- API 只改数据库状态，worker 通过 `db.refresh(task)` 感知变化
- cancelled 任务最终状态必须是 `cancelled`，不会变成 `failed`

---

## 配置说明

| 环境变量 | 说明 | 默认值 |
|----------|------|--------|
| `LLM_MOCK_MODE` | 语言审校是否使用 mock | `true` |
| `LOGIC_LLM_MOCK_MODE` | 结构逻辑层是否使用 mock | `true` |
| `LLM_API_KEY` | OpenAI 兼容 API key | — |
| `LLM_BASE_URL` | OpenAI 兼容 base_url | — |
| `LLM_MODEL` | 模型名 | `gpt-4o-mini` |
| `LLM_TIMEOUT_SECONDS` | 请求超时 | `180` |
| `LLM_MAX_RETRIES` | SDK 重试次数 | `2` |
| `LOGIC_LLM_MAX_CALLS_PER_TASK` | 结构逻辑层每任务最大 LLM 调用次数 | `20` |
| `LOGIC_LLM_RATE_LIMIT_RPM` | 结构逻辑层 RPM 限流 | `10` |
| `DATABASE_URL` | PostgreSQL 连接串 | `postgresql://docproof:docproof@localhost:5432/docproof` |
| `REDIS_URL` | Redis 连接串 | `redis://localhost:6379/0` |

---

## 文档

- [PRD.md](docs/PRD.md) — 产品需求
- [ARCHITECTURE.md](docs/ARCHITECTURE.md) — 系统架构
- [API.md](docs/API.md) — API 契约
- [DATA_CONTRACTS.md](docs/DATA_CONTRACTS.md) — 数据模型
- [PIPELINE.md](docs/PIPELINE.md) — Pipeline 流程

---

## License

MIT
