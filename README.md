# DocProof Agent

DocProof Agent 是一个面向 `.docx` 长篇学术论文 / 报告的智能预审系统。它不是直接替用户改写 Word 原文的普通润色工具，而是通过“结构解析 + 规则检查 + 语言审校 + 结构逻辑审查 + 安全输出”的方式，生成可下载的审校结果文件。

当前版本已经完成 MVP 主流程：

```text
上传 .docx
→ 创建审校任务
→ Celery worker 执行 pipeline
→ 解析段落与保护公式
→ 格式检查
→ mock LLM 语言审校
→ 结构逻辑审查 / 严格审稿人规则检查 / 风险校准
→ 生成 docx / xlsx / html 结果
→ 前端下载
```

> 原始 `.docx` 永不修改。所有结果都会生成到 `storage/outputs/{task_id}/`。

---

## 1. 功能概述

### 已实现

- `.docx` 文件上传
- 文档结构解析
- 自然段切分
- 段落类型识别：
  - 正文
  - 标题
  - 公式段
  - 图题
  - 表题
  - 参考文献
  - 空段
  - 代码 / 符号密集段
- 公式段保护，默认跳过语言审校
- 基于 `academic_cn` 模板的格式检查
- mock LLM 学术语言审校
- 结构逻辑审查：
  - 大纲构建
  - 章节摘要
  - 全局逻辑问题检查
  - 严格审稿人规则检查
  - 风险校准
- 异步任务处理：
  - FastAPI
  - PostgreSQL
  - Redis
  - Celery worker
- 前端 MVP：
  - 上传页
  - 审校配置
  - 任务进度页
  - 结果下载页
- 输出文件：
  - `{safe_original_name}_AI_review.docx`
  - `{safe_original_name}_AI_review_table.xlsx`
  - `{safe_original_name}_AI_report.html`

### 当前仍为 mock / rule-based 的部分

当前版本还没有接入真实大模型 API。

现阶段使用：

- `MockLLMClient`：模拟语言审校
- `MockLogicLLMClient`：模拟结构摘要
- rule-based `global_logic_review_engine`
- rule-based `strict_critic_agent`
- rule-based `risk_calibrator`

后续可接入 OpenAI、Claude、DeepSeek、通义千问或本地模型，但 mock 模式应始终保留。

---

## 2. 技术栈

### 后端

- Python 3.11+
- FastAPI
- Pydantic
- SQLAlchemy
- PostgreSQL
- Redis
- Celery

### 文档处理

- python-docx
- lxml
- openpyxl

### 前端

- Next.js
- TypeScript
- Tailwind CSS

### 存储

- `storage/uploads`
- `storage/outputs`

---

## 3. 项目结构

```text
docproof-agent/
  CLAUDE.md
  README.md
  docker-compose.yml
  .env.example

  docs/
    PRD.md
    ARCHITECTURE.md
    API.md
    DATA_CONTRACTS.md
    PIPELINE.md
    WORK_LOG.md
    plans/

  storage/
    uploads/
    outputs/

  backend/
    app/
      main.py
      core/
      api/
      db/
      schemas/
      services/
      workers/
      utils/
      config/
    tests/
    requirements.txt
    Dockerfile

  frontend/
    app/
    components/
    lib/
    types/
    package.json
    Dockerfile
```

完整工程约束以 `CLAUDE.md` 为最高优先级。

---

## 4. 环境要求

建议开发环境：

- Windows 10 / 11
- Python 3.11+
- Node.js 18+
- Docker Desktop
- Docker Compose v2
- PowerShell

需要的后台服务：

- PostgreSQL
- Redis

推荐通过 Docker 启动 PostgreSQL 和 Redis，不建议在 Windows 本机单独安装。

---

## 5. 首次启动

以下命令默认在 Windows PowerShell 中执行。

### 5.1 启动 PostgreSQL 和 Redis

进入项目根目录：

```powershell
cd "D:\Pycharm Project\docproof-agent"
```

启动服务：

```powershell
docker compose up -d postgres redis
```

查看容器：

```powershell
docker ps
```

应看到类似：

```text
postgres
redis
```

检查 PostgreSQL 端口：

```powershell
Test-NetConnection localhost -Port 5432
```

如果看到：

```text
TcpTestSucceeded : True
```

说明 PostgreSQL 已可连接。

> 如果 Docker 拉取镜像失败，通常是 Docker Desktop 没有配置代理。可在 Docker Desktop → Settings → Resources → Proxies 中配置 HTTP / HTTPS 代理。

---

### 5.2 安装后端依赖

```powershell
cd "D:\Pycharm Project\docproof-agent\backend"
python -m pip install -r requirements.txt
```

如果 Celery 启动时报 Redis client 相关错误，请确认安装了：

```powershell
python -m pip install redis
```

并确认：

```powershell
python -c "import redis; print(redis.__version__)"
```

`backend/requirements.txt` 中应包含：

```text
redis>=5.0.0
```

---

### 5.3 初始化数据库表

当前项目尚未接入 Alembic migration，首次启动 PostgreSQL 后需要手动创建表：

```powershell
cd "D:\Pycharm Project\docproof-agent\backend"

python -c "from app.db.session import engine; from app.db.base import Base; import app.db.models; Base.metadata.create_all(bind=engine); print('tables created:', list(Base.metadata.tables.keys()))"
```

正常输出中应包含：

```text
documents
review_tasks
paragraphs
review_results
format_issues
output_files
```

如果上传文件时报：

```text
relation "documents" does not exist
```

说明数据库表还没有初始化，请先执行本步骤。

---

## 6. 启动开发服务

建议打开 4 个 PowerShell 窗口。

### 6.1 启动基础设施

```powershell
cd "D:\Pycharm Project\docproof-agent"
docker compose up -d postgres redis
```

---

### 6.2 启动后端 API

```powershell
cd "D:\Pycharm Project\docproof-agent\backend"
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

健康检查：

```powershell
curl http://localhost:8000/api/health
```

---

### 6.3 启动 Celery worker

Windows 下建议使用 `-P solo`：

```powershell
cd "D:\Pycharm Project\docproof-agent\backend"
python -m celery -A app.workers.celery_app worker --loglevel=info -P solo
```

如果不加 `-P solo`，Celery 在 Windows 上可能出现进程池相关问题。

---

### 6.4 启动前端

```powershell
cd "D:\Pycharm Project\docproof-agent\frontend"
npm.cmd install
npm.cmd run dev
```

打开：

```text
http://localhost:3000
```

如果 PowerShell 报：

```text
无法加载文件 npm.ps1，因为在此系统上禁止运行脚本
```

请使用：

```powershell
npm.cmd run dev
```

而不是 `npm run dev`。

---

## 7. 使用流程

1. 打开前端首页：

```text
http://localhost:3000
```

2. 上传 `.docx` 文件。
3. 选择审校模式：
   - `combined`
   - `format_only`
   - `language_only`
4. 选择审校力度：
   - `mild`
   - `standard`
   - `strict`
5. 点击开始审校。
6. 进入任务进度页。
7. 等待任务完成。
8. 下载结果文件：
   - Word 审校文件
   - Excel 审校对照表
   - HTML 审校报告

---

## 8. 输出文件说明

所有输出保存到：

```text
storage/outputs/{task_id}/
```

### Word 输出

文件名：

```text
{safe_original_name}_AI_review.docx
```

特点：

- 复制原始 docx
- 原文完整保留
- 文档末尾追加“AI 审校建议附录”
- Phase 8 已接入后，附录末尾还会追加“结构逻辑与深度审查”
- 不使用 Word comments
- 不使用 Track Changes
- 不修改原始文件

### Excel 输出

文件名：

```text
{safe_original_name}_AI_review_table.xlsx
```

内容：

- 主 sheet：逐段审校对照表
- Phase 8 已接入后，会新增 sheet：
  - `逻辑审查与风险校准`

### HTML 输出

文件名：

```text
{safe_original_name}_AI_report.html
```

内容：

- 文档统计
- 格式问题统计
- 高风险 / 需修改段落
- Phase 8 已接入后，包含：
  - 结构逻辑审查
  - 严格审稿人意见
  - 风险校准摘要

---

## 9. 审校模式说明

### `format_only`

只执行格式检查。

不执行语言审校，也不执行 Phase 8 结构逻辑审查。

### `language_only`

只执行语言审校。

不执行格式检查，也不执行 Phase 8 结构逻辑审查。

### `combined`

执行：

- 格式检查
- 语言审校
- Phase 8 结构逻辑审查
- 严格审稿人规则检查
- 风险校准

### `strict_reviewer`

当前仍保留为枚举和接口占位。

本版本中仍会返回 `NotImplementedError`，尚未作为独立审校模式启用。

---

## 10. 测试

### 后端全量测试

```powershell
cd "D:\Pycharm Project\docproof-agent\backend"
python -m pytest tests -q
```

### 指定测试

```powershell
python -m pytest tests/test_pipeline.py tests/test_output_generators.py -q -vv --tb=short
```

### 前端构建

```powershell
cd "D:\Pycharm Project\docproof-agent\frontend"
npm.cmd run build
```

---

## 11. 手动 E2E 验收清单

使用真实 `.docx` 文件验证：

```text
1. 启动 PostgreSQL 和 Redis
2. 初始化数据库表
3. 启动 FastAPI backend
4. 启动 Celery worker
5. 启动 frontend
6. 上传 .docx
7. 创建 combined 审校任务
8. 等待任务 completed
9. 下载 docx / xlsx / html
10. 打开 HTML，确认有：
    - 结构逻辑审查
    - 严格审稿人意见
    - 风险校准摘要
11. 打开 DOCX，确认附录末尾有：
    - 结构逻辑与深度审查
12. 打开 XLSX，确认有：
    - 逻辑审查与风险校准 sheet
13. 确认原始 docx 没有被修改
```

---

## 12. 常见问题

### 12.1 `docker-compose` 不是可识别命令

新版 Docker Compose 使用：

```powershell
docker compose
```

不是：

```powershell
docker-compose
```

---

### 12.2 `version is obsolete`

如果运行 `docker compose` 时看到：

```text
the attribute `version` is obsolete
```

这是 Docker Compose v2 的警告，可以先忽略。后续可删除 `docker-compose.yml` 顶部的 `version:` 字段。

---

### 12.3 Docker 无法拉取镜像

如果看到：

```text
Docker Desktop has no HTTPS proxy
```

请在 Docker Desktop 中配置代理：

```text
Settings → Resources → Proxies
```

常见代理地址：

```text
http://127.0.0.1:7890
```

具体端口以你的代理软件为准。

---

### 12.4 Celery 报 `NoneType has no attribute Redis`

通常是 Python 环境缺少 Redis client。

修复：

```powershell
cd "D:\Pycharm Project\docproof-agent\backend"
python -m pip install redis
```

并确保 `requirements.txt` 中包含：

```text
redis>=5.0.0
```

---

### 12.5 上传时报 `relation "documents" does not exist`

说明 PostgreSQL 数据库表还没创建。

运行：

```powershell
cd "D:\Pycharm Project\docproof-agent\backend"
python -c "from app.db.session import engine; from app.db.base import Base; import app.db.models; Base.metadata.create_all(bind=engine)"
```

---

### 12.6 下载时报 `File not found`

请确认：

1. 任务是修复路径后重新创建的新任务。
2. 输出文件实际存在于：

```text
storage/outputs/{task_id}/
```

3. `OutputFile.file_path` 指向项目根目录下的 `storage/outputs`，而不是 `backend/storage/outputs`。

Phase 8D 后 pipeline 应统一使用：

```text
settings.STORAGE_OUTPUTS_DIR
```

避免下载接口安全校验误判。

---

## 13. 当前状态

已完成：

- Phase 1：项目骨架 + 契约文件
- Phase 2：docx 解析 + 段落分类
- Phase 3：格式检查
- Phase 4：语言审校 mock
- Phase 5：统一 pipeline + 输出文件
- Phase 6：API + DB + Celery
- Phase 7：前端 MVP
- Phase 8A：outline builder + summarizer
- Phase 8B：global logic review engine
- Phase 8C：strict critic + risk calibrator
- Phase 8D：接入 pipeline + 输出文件

当前版本已经具备完整 MVP 主流程。

---

## 14. 后续路线

建议后续阶段：

### Phase 9：真实 LLM 接入

- 接入 OpenAI / Claude / DeepSeek / 通义千问之一
- 保留 mock 模式
- 增加 API key 配置
- 增加超时、重试、JSON 校验、失败兜底

### Phase 10：数据库迁移

- 引入 Alembic
- 用 migration 替代手动 `Base.metadata.create_all`

### Phase 11：产品化部署与安全

- 用户登录
- 文件权限
- 历史任务列表
- 文件生命周期管理
- 部署文档
- 日志与监控

---

## 15. 重要原则

- 原始 `.docx` 永不修改
- 所有输出写入 `storage/outputs/{task_id}/`
- 公式段默认保护并跳过语言审校
- mock 模式必须保留
- CLI / API / Worker 共用同一套 pipeline
- 不做 Word comments
- 不做 Track Changes
- 不做 Word 插件
