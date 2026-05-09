# DocProof Agent -- 架构文档

## 总体架构

```
用户 -> Next.js 前端 -> FastAPI 后端 -> Celery Worker -> Pipeline
                                                         |
                                              docx 解析 -> 段落分类 -> 格式检查 -> 语言审校 -> 结构逻辑审查 -> 输出生成
                                                         |
                                                         v
                                                    PostgreSQL
```

## 技术栈

- **后端**：Python 3.11+ / FastAPI / Pydantic / SQLAlchemy 2.0 / Celery / Redis / PostgreSQL
- **文档处理**：python-docx / lxml / openpyxl
- **前端**：Next.js / TypeScript / Tailwind CSS
- **LLM**：
  - 语言审校层：`MockLLMClient`（默认）/ `OpenAICompatibleClient`（真实 LLM）
  - 结构逻辑层：`MockLogicLLMClient`（默认）/ `OpenAICompatibleLogicClient`（真实 LLM，section/chapter/document 级）

## 核心原则

1. 原始 `.docx` 永不修改
2. CLI、API、Worker 共用同一套 pipeline（`run_review_pipeline`）
3. 业务逻辑在 `services/`，不在 route 中
4. 数据结构以 `schemas/` 中的 Pydantic model 为准
5. 枚举统一定义在 `core/enums.py`
6. 所有输出保存到 `storage/outputs/{task_id}/`
7. 语言审校层与结构逻辑层独立开关：`LLM_MOCK_MODE` vs `LOGIC_LLM_MOCK_MODE`
8. 所有真实 LLM 失败自动 fallback 到 mock，任务不中断

## LLM 层架构

```
Language Review Layer          Logic Layer
    |                              |
MockLLMClient               MockLogicLLMClient
    |                              |
OpenAICompatibleClient      OpenAICompatibleLogicClient
    |                              |
    v                              v
LLM Factory                 Logic Factory
    |                              |
    +-----------+   +--------------+
                |   |
                v   v
         HybridLogicLLMClient
         (fallback wrapper)
```

### Language Review Layer

- `MockLLMClient`：默认开启，不调用任何外部 API，基于关键词命中规则返回模拟审校结果
- `OpenAICompatibleClient`：OpenAI SDK 兼容协议，支持 response_format={"type": "json_object"}
- 失败自动 fallback：不支持 response_format 的 provider 首次失败后永久关闭该选项

### Logic Layer

- `MockLogicLLMClient`：基于截断规则生成段落/章节摘要
- `OpenAICompatibleLogicClient`：真实 LLM，仅用于 section/chapter/document 级摘要
- `HybridLogicLLMClient`：包装器，paragraph 始终 mock，其他层级优先真实 LLM 并带 fallback
- 每任务调用上限：`LOGIC_LLM_MAX_CALLS_PER_TASK`（默认 20），耗尽后全部 fallback

## 任务控制架构

```
API (POST /tasks/{id}/pause)
    |
    v
DB (review_tasks.status = paused)
    ^
    |
Worker (_check_control: db.refresh(task))
    |
    +-- paused  -> sleep(3) + refresh 循环
    +-- cancelled -> raise TaskCancelled
    +-- resumed   -> continue
```

- **cooperative 模式**：API 只改 DB，worker 在 checkpoint 感知变化
- **不强制杀进程**：当前段落处理完成后响应
- **cancelled 最终状态**：`cancelled`，不会变成 `failed`
