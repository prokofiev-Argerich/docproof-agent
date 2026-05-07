# DocProof Agent

DocProof Agent 是一个面向 `.docx` 长篇学术论文 / 报告的智能预审系统。它不是直接替用户改写 Word 原文的普通润色工具，而是通过“结构解析 + 规则检查 + 语言审校 + 结构逻辑审查 + 安全输出”的方式，生成可下载的审校结果文件。

当前版本已经完成 MVP 主流程：

```text
上传 .docx
→ 创建审校任务
→ Celery worker 执行 pipeline
→ 解析段落与保护公式
→ 格式检查
→ mock / 真实 LLM 语言审校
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
- 学术语言审校（mock 模式默认开启，可切换到 OpenAI 兼容真实 API）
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
  - 任务暂停 / 恢复 / 取消（cooperative）
- 前端 MVP：
  - 上传页
  - 审校配置
  - 任务进度页（每 3 秒轮询、支持暂停 / 继续 / 取消）
  - 结果下载页
- 输出文件：
  - `{safe_original_name}_AI_review.docx`
  - `{safe_original_name}_AI_review_table.xlsx`
  - `{safe_original_name}_AI_report.html`

### LLM 当前接入情况

语言审校层默认走 mock，但已实现可切换到真实大模型 API：

- `MockLLMClient`：默认开启，不调用任何外部 API
- `OpenAICompatibleClient`：OpenAI 兼容协议客户端，已接入 LLM Factory，可对接 OpenAI / DeepSeek / Moonshot / 通义千问 / 本地 vLLM 等任何 OpenAI 兼容端点
- 通过环境变量 `LLM_MOCK_MODE` 与 `LLM_PROVIDER` 切换，详见第 5.0 节

结构逻辑层仍为 mock + rule-based：

- `MockLogicLLMClient`：模拟章节摘要
- rule-based `global_logic_review_engine`
- rule-based `strict_critic_agent`
- rule-based `risk_calibrator`

mock 模式应始终保留。

---

## 2. 技术栈

### 后端

- Python 3.11+
- FastAPI
- Pydantic / Pydantic Settings
- SQLAlchemy
- PostgreSQL
- Redis
- Celery
- OpenAI SDK（OpenAI 兼容协议客户端，可对接多家服务）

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
  structure.md            # 文件树参考
  docker-compose.yml
  .env.example            # 环境变量模板（复制为 backend/.env 使用）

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
      core/                 # config, enums, logging, exceptions
      api/routes/           # health, files, tasks, downloads
      db/                   # base, session, models
      schemas/              # 含 logic.py（Phase 8 schemas）
      services/
        llm/                # base, mock_client, openai_client, factory
                            # logic_base, mock_logic_client, logic_factory
        output/             # docx / xlsx / html generators
        pipeline.py
        outline_builder.py
        summarizer.py
        global_logic_review_engine.py
        strict_critic_agent.py
        risk_calibrator.py
        ...
      workers/              # celery_app, tasks
      utils/
      config/style_templates/academic_cn.json
    tests/
    test_llm_connection.py  # 真实 LLM 连通性脚本
    requirements.txt
    Dockerfile

  frontend/
    app/                    # Next.js App Router
    components/             # FileUpload / ReviewConfigForm /
                            # TaskProgress / ResultTabs / DownloadPanel
    lib/api.ts
    types/api.ts
    package.json
    Dockerfile
```

> 完整工程约束以 `CLAUDE.md` 为最高优先级，详细文件树见 `structure.md`。环境变量模板见根目录的 `.env.example`,复制到 `backend/.env` 即可使用。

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

### 5.0 配置环境变量

将根目录的 `.env.example` 复制到 `backend/.env`，mock 模式可直接使用无需修改：

```powershell
copy .env.example backend\.env
```

文件内容如下：
APP_NAME=DocProof Agent
APP_VERSION=0.1.0
DEBUG=true

DATABASE_URL=postgresql://docproof:docproof@localhost:5432/docproof
REDIS_URL=redis://localhost:6379/0

# LLM 配置（默认 mock，不会调用任何外部 API）
LLM_MOCK_MODE=true
LLM_PROVIDER=mock
LLM_API_KEY=
LLM_BASE_URL=
LLM_MODEL=gpt-4o-mini
LLM_TIMEOUT_SECONDS=60
LLM_MAX_RETRIES=2
```

如需切换到真实 LLM，把上面 LLM 段改成：

```dotenv
LLM_MOCK_MODE=false
LLM_PROVIDER=openai_compatible
LLM_API_KEY=sk-xxxxxxxx
LLM_BASE_URL=https://api.openai.com/v1
LLM_MODEL=gpt-4o-mini
```

`LLM_PROVIDER=openai_compatible` 兼容所有 OpenAI 协议端点，常见 `LLM_BASE_URL` 例：

| 服务 | base_url 示例 |
|------|---------------|
| OpenAI | `https://api.openai.com/v1` |
| DeepSeek | `https://api.deepseek.com/v1` |
| Moonshot | `https://api.moonshot.cn/v1` |
| 通义千问（DashScope 兼容模式） | `https://dashscope.aliyuncs.com/compatible-mode/v1` |
| 本地 vLLM / Ollama | 自定义 |

切换后建议先跑连通性测试（详见 5.4）。

---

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

`backend/requirements.txt` 中已包含：

```text
redis==5.1.1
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

### 5.4 (可选) 真实 LLM 连通性测试

如果在 5.0 节将 `LLM_MOCK_MODE` 设为 `false` 接入了真实 API，可以先跑一段简短测试再启动整套服务：

```powershell
cd "D:\Pycharm Project\docproof-agent\backend"
python test_llm_connection.py
```

脚本会：

- 打印当前 `LLM_*` 配置（API key 仅显示前几位）
- 通过 LLM Factory 拿到客户端类型
- 用一段简短中文向真实 LLM 发起一次审校请求
- 打印结果或错误码，并提示常见排查方向（401 / 400 / 404 / 超时）

mock 模式下也可运行，会打印 `MockLLMClient`，便于验证 Factory 流程没问题。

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
6. 进入任务进度页：
   - 进度条每 3 秒自动刷新
   - 在解析 / 格式检查 / 语言审校阶段可点击 **暂停**
   - 暂停后按钮变成 **继续**
   - 任意未结束阶段都可 **取消**
   - 暂停 / 取消会在当前段落处理完成后生效（cooperative cancel）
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
- 在 `combined` 模式下，附录末尾还会追加“结构逻辑与深度审查”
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
- 在 `combined` 模式下，会新增 sheet：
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
- 在 `combined` 模式下，包含：
  - 结构逻辑审查
  - 严格审稿人意见
  - 风险校准摘要

---

## 9. 审校模式说明

### `format_only`

只执行格式检查。

不执行语言审校，也不执行结构逻辑审查（Phase 8）。

### `language_only`

只执行语言审校。

不执行格式检查，也不执行结构逻辑审查（Phase 8）。

### `combined`

依次执行：

- 格式检查
- 语言审校
- 大纲构建（outline_builder）
- 章节摘要（summarizer）
- 全局逻辑审查（global_logic_review_engine）
- 严格审稿人规则检查（strict_critic_agent）
- 风险校准（risk_calibrator）

### `strict_reviewer`

仍保留为枚举与接口占位。

调用该模式时 pipeline 会抛出 `NotImplementedError`，
对应 API 未来会返回 `501 Not Implemented`，尚未作为独立审校模式启用。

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

### 真实 LLM 连通性测试

```powershell
cd "D:\Pycharm Project\docproof-agent\backend"
python test_llm_connection.py
```

详见 5.4 节。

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
8. 在任务进度页测试：暂停 → 继续 → 取消（任选其一）
9. 重新创建一个任务，等待 completed
10. 下载 docx / xlsx / html
11. 打开 HTML，确认有：
    - 结构逻辑审查
    - 严格审稿人意见
    - 风险校准摘要
12. 打开 DOCX，确认附录末尾有：
    - 结构逻辑与深度审查
13. 打开 XLSX，确认有：
    - 逻辑审查与风险校准 sheet
14. 确认原始 docx 没有被修改
15. (可选) 切换到真实 LLM，重复 7~14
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

并确保 `requirements.txt` 中包含 `redis==5.1.1`（语义上 ≥5.0.0）。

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
- Phase 7：前端 MVP（含任务暂停 / 恢复 / 取消）
- Phase 8A：outline builder + summarizer
- Phase 8B：global logic review engine
- Phase 8C：strict critic + risk calibrator
- Phase 8D：接入 pipeline + 输出文件
- Phase 9A：OpenAI 兼容 LLM 客户端 + Factory + `.env` 切换 + 连通性测试脚本

当前版本已经具备完整 MVP 主流程，并支持切换到真实 LLM。

---

## 14. 后续路线

建议后续阶段：

### Phase 9B：LLM 健壮性强化

- 增加 JSON Schema 严格校验和失败兜底
- 配置化的超时 / 重试 / 速率限制
- 多 provider 抽象（Anthropic 原生协议、Gemini 等非 OpenAI 协议）
- token 用量统计 / 成本日志

### Phase 9C：结构逻辑层接入真实 LLM

- 把 `summarizer` 中的 `MockLogicLLMClient` 切换到真实模型
- 评估 `global_logic_review_engine` / `strict_critic_agent` 由 rule-based 升级为 LLM 辅助的可行性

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
