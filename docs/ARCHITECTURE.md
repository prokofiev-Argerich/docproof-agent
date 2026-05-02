# DocProof Agent — 架构文档

## 总体架构

```
用户 → Next.js 前端 → FastAPI 后端 → Celery Worker → Pipeline
                                                         ↓
                                              docx 解析 → 段落分类 → 格式检查 → 语言审校 → 输出生成
```

## 技术栈

- 后端：Python 3.11+ / FastAPI / Pydantic / SQLAlchemy / Celery / Redis / PostgreSQL
- 文档处理：python-docx / lxml / openpyxl
- 前端：Next.js / TypeScript / Tailwind CSS
- LLM：mock_client（MVP）→ OpenAI / Claude / DeepSeek（后续）

## 核心原则

1. 原始 `.docx` 永不修改
2. CLI、API、Worker 共用同一套 pipeline
3. 业务逻辑在 `services/`，不在 route 中
4. 数据结构以 `schemas/` 中的 Pydantic model 为准
5. 枚举统一定义在 `core/enums.py`
6. 所有输出保存到 `storage/outputs/{task_id}/`
