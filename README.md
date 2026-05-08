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




## 2. 首次启动


### 配置环境变量

将根目录的 `.env.example` 复制到 `backend/.env`，mock 模式可直接使用无需修改：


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

###  启动 PostgreSQL 和 Redis

启动服务：

```powershell
docker compose up -d postgres redis
```


---

### 安装后端依赖

```powershell
cd backend
python -m pip install -r requirements.txt
```

### 初始化数据库表

，首次启动 PostgreSQL 后需要手动创建表：

```powershell
cd backend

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



## 启动服务


docker compose up -d postgres redis
```
cd backend
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```
curl http://localhost:8000/api/health
```
cd backend
python -m celery -A app.workers.celery_app worker --loglevel=info -P solo
```

如果不加 `-P solo`，Celery 在 Windows 上可能出现进程池相关问题。

---
cd frontend"
npm.cmd install
npm.cmd run dev
```

打开：

```text
http://localhost:3000
```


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



-
