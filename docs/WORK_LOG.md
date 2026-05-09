# DocProof Agent Work Log

## Current Status

| 阶段 | 状态 |
|------|------|
| Phase 1-5 (骨架/解析/格式/LLM Mock/Pipeline) | 已完成 |
| Phase 6 (API/DB/Celery/下载) | 已完成 |
| Phase 7 (前端 MVP) | 已完成 |
| Phase 8A (Logic Schema + Outline Builder + Summarizer) | 已完成 |
| Phase 8B (Global Logic Review Engine) | 已完成 |
| Phase 8C (Strict Critic + Risk Calibrator) | 已完成 |
| Phase 8D (Pipeline 接入 + 输出文件) | 已完成 |
| Phase 9A (OpenAI 兼容 LLM 客户端) | 已完成 |
| Phase 9B (LLM 健壮性强化) | 已完成 |
| Phase 9C (结构逻辑层真实 LLM) | 已完成 |
| Cooperative Pause/Resume/Cancel | 已完成 |

---

## Phase 9C Completed

- 新增 `backend/app/services/llm/openai_logic_client.py`：
  - `OpenAICompatibleLogicClient` 实现 section/chapter/document 级真实 LLM 摘要
  - 段落摘要始终 mock，避免长文档请求爆炸
  - 首尾截断输入（保留 head + tail），不丢失结论信息
  - `_call_llm()` 空返回主动 raise，不生成空 summary
  - `LOGIC_LLM_RATE_LIMIT_RPM <= 0` 时跳过限流
- 重写 `backend/app/services/llm/logic_factory.py`：
  - 修复旧 bug：`LLM_MOCK_MODE=false` 时仍返回 mock 的问题
  - 新增 `HybridLogicLLMClient`：
    - paragraph 层直接走 fallback mock（零 API 调用）
    - section/chapter/document 优先走真实 LLM，异常时 fallback
    - `LOGIC_LLM_MAX_CALLS_PER_TASK` 计数器绑定单次 build_summaries，耗尽后全部 fallback
- `backend/app/core/config.py` 追加：
  - `LOGIC_LLM_MOCK_MODE`
  - `LOGIC_LLM_RATE_LIMIT_RPM`
  - `LOGIC_LLM_MAX_CALLS_PER_TASK`
  - `LOGIC_LLM_MAX_TOKENS`
  - `LOGIC_LLM_TIMEOUT_SECONDS`
- 结构逻辑层与语言审校层独立开关：
  - `LLM_MOCK_MODE=false` + `LOGIC_LLM_MOCK_MODE=true` = 语言审校真实 LLM + 结构逻辑 mock
- 未修改 pipeline、output generators、DB、Frontend、API。

## Phase 9C Validation

- `py_compile` 通过：config.py、logic_factory.py、openai_logic_client.py
- 静态验证通过：
  - Config 字段类型正确
  - Factory mock 模式返回 `MockLogicLLMClient`
  - Hybrid `max_calls=0` 时全部 fallback
  - Hybrid `max_calls=1` 时首次走 primary，第二次 fallback
  - Paragraph 始终 fallback，不计入 call_count
  - Exception fallback warning 日志格式正确
- 编译通过：所有相关文件

---

## Phase 9B Completed

- `backend/app/services/llm/openai_client.py`：
  - 新增 `_supports_response_format` client-level flag
  - 首次遇到不支持 response_format 的 provider 时设置 flag=false
  - 后续所有段落直接不带 response_format，避免每段都失败一次
  - 收窄 fallback 触发条件：仅 `BadRequestError` + message 含 "response_format"/"json_object"
  - 网络错误 / timeout / 429 / 5xx 不重试为无 response_format 请求
  - 最坏 HTTP attempt：支持 provider 1 次，不支持 provider 首次 2 次，后续 1 次
- `backend/app/schemas/review.py`：支持 usage metadata 透传
- `backend/app/services/llm/factory.py`：扩展为支持 OpenAICompatibleClient
- `backend/app/services/prompt_builder.py`：适配 OpenAI JSON 模式
- `backend/app/services/result_validator.py`：增强结果校验
- `backend/app/workers/tasks.py`：整合真实 LLM 调用
- `backend/app/core/config.py`：追加 `LLM_RATE_LIMIT_RPM`、`LLM_PARSE_RETRY_ENABLED`
- Mock 模式完全不受影响。

## Phase 9B Validation

- `py_compile` 通过：7 个修改文件
- 静态验证通过：response_format flag、BadRequestError 识别、空返回处理
- 未修改 output generators、pipeline contract、DB、Frontend。

---

## Phase 9A Completed

- 实现 `OpenAICompatibleClient`：OpenAI SDK 兼容协议客户端
- 接入 `LLMFactory`：通过 `LLM_PROVIDER` 环境变量切换 mock / openai_compatible
- `.env.example` 更新：提供 mock 和真实 LLM 两种配置模板
- 新增 `backend/test_llm_connection.py`：真实 LLM 连通性测试脚本
- 支持对接：OpenAI / DeepSeek / Moonshot / 通义千问 / 本地 vLLM 等任何 OpenAI 兼容端点
- 语言审校层：mock 默认开启，可切换到真实 API

---

## Cooperative Pause/Resume/Cancel Completed

- `backend/app/api/routes/tasks.py`：已具备 pause/resume/cancel 端点（历史实现）
- `backend/app/workers/tasks.py`：已具备 cooperative control（历史实现）
- `backend/app/services/language_review_engine.py`：
  - 防御性修复：在 `except Exception` 前增加 `except TaskCancelled: raise`
  - 防止未来重构时 `TaskCancelled` 被意外吞掉
- `frontend/components/TaskProgress.tsx`：已具备完整 UI（历史实现）
- `frontend/lib/api.ts`：已具备 pause/resume/cancel API 封装（历史实现）
- 状态机：
  - pause 允许：queued / parsing / classifying / checking_format / reviewing_language
  - cancel 允许：queued / parsing / classifying / checking_format / reviewing_language / generating_outputs / paused
  - cancelled 最终状态为 `cancelled`，不会变成 `failed`
- 前端按钮规则：
  - queued/parsing/classifying/checking_format/reviewing_language → 暂停 + 取消
  - generating_outputs → 只显示取消
  - paused → 继续 + 取消
  - completed/failed/cancelled → 不显示按钮

---

## Phase 8D Completed

- 将 Phase 8A / 8B / 8C 接入主 pipeline。
- `ReviewPipelineResult` 新增 Phase 8 可选字段：
  - `logic_context`
  - `global_logic_result`
  - `strict_critic_result`
  - `risk_calibration_result`
- Phase 8 逻辑仅在 `ReviewMode.COMBINED` 下执行。
- `FORMAT_ONLY` 和 `LANGUAGE_ONLY` 不执行 Phase 8 逻辑。
- `STRICT_REVIEWER` 仍保持 `NotImplementedError`。
- HTML report 新增：结构逻辑审查、严格审稿人意见、风险校准摘要。
- Review DOCX 附录新增"结构逻辑与深度审查"。
- Review XLSX 新增"逻辑审查与风险校准"工作表。
- 修复 output path 不一致导致下载 404 的问题：
  - pipeline 改为使用 `settings.STORAGE_OUTPUTS_DIR`
  - output generator、OutputFile.file_path、downloads.py 安全校验路径保持一致

## Phase 8D Validation

- 后端全量测试通过。
- 前端 production build 通过。
- 手动 E2E 验证：上传 → combined 任务 → 下载 → Phase 8 内容进入输出文件。

---

## Phase 8C Completed

- 新增 `backend/app/services/strict_critic_agent.py`：
  - rule-based 严格审稿人检查
  - 重点检查证据不足、结论过强、方法细节不足、章节逻辑断裂、高风险问题放大
  - 不接真实 LLM，不接 pipeline，不修改输出生成器
- 新增 `backend/app/services/risk_calibrator.py`：
  - 风险校准：高置信度升级、低置信度限制
  - 避免低风险问题被过度放大
- 扩展 `backend/app/schemas/logic.py`：
  - 新增 `StrictCriticFinding`
  - 新增 `StrictCriticResult`
  - 新增 `RiskCalibrationResult`
- 新增测试 34 个：strict critic 17 个 + risk calibrator 17 个
- 后端全量测试：`234 passed, 0 failed`

---

## Phase 8B Completed

- 新增 `backend/app/services/global_logic_review_engine.py`：
  - standalone 全局结构逻辑审查引擎
  - 输入 `DocumentLogicContext`，输出 `GlobalLogicReviewResult`
  - 本阶段不接入 pipeline，不修改 output generators / API / Worker / DB / Frontend
- 扩展 `backend/app/schemas/logic.py`：新增 `LogicIssue`、`GlobalLogicReviewResult`
- 新增 `backend/tests/test_global_logic_review_engine.py`：15 个测试
- 后端全量测试：`200 passed, 0 failed`

---

## Phase 8A Completed

- 新增 `backend/app/schemas/logic.py`：Phase 8 结构逻辑相关数据模型
- 新增 `backend/app/services/outline_builder.py`：从 ParsedParagraph 构建标题树
- 新增 `backend/app/services/summarizer.py`：段落/小节/章节/全文四级摘要
- 新增 Logic LLM mock 基础设施：`logic_base.py`、`mock_logic_client.py`、`logic_factory.py`
- 新增测试 40 个：outline builder 21 + mock logic client 11 + summarizer 8
- 后端全量测试：`185 passed, 0 failed`

---

## Phase 7 Completed

- 前端首页 `/`：上传 + 审校配置 + 创建任务跳转
- `FileUpload` 组件：文件选择/拖拽 + `.docx` 校验
- `ReviewConfigForm`：review_mode / review_strength
- 任务进度页 `/tasks/[taskId]`：轮询 + 进度条 + 跳转结果页
- 结果页 `/tasks/[taskId]/result`：查询下载文件 + 生成下载链接
- 前端 API 封装：`uploadFile`、`createTask`、`getTaskStatus`、`getDownloads`、`getDownloadUrl`
- `backend/app/main.py` 添加最小 CORS 支持
- 前端 `npm run build` 通过

---

## Phase 6 Completed

- `POST /api/files/upload`：`.docx` 上传、安全化文件名、保存到 storage/uploads
- `POST /api/tasks`：创建审校任务、校验 MVP 参数、Celery 入队
- `GET /api/tasks/{task_id}`：查询任务状态
- `GET /api/tasks/{task_id}/downloads`：查询下载文件列表
- `GET /api/files/download/{file_id}`：安全下载（Path.resolve + relative_to 边界校验）
- Celery worker：`process_review_task` 调用 `run_review_pipeline`
- DB persistence：paragraphs / format_issues / review_results / output_files / document stats
- 后端全量测试：`145 passed, 0 failed`

---

## Phase 5 Completed

- `run_review_pipeline`：统一 pipeline 入口
- `review_docx_generator`：appendix 模式（原文 + AI 审校建议附录）
- `review_table_generator`：openpyxl 逐段对照表
- `html_report_generator`：统计 + 高风险段落
- 根据 review_mode 分发：format_only / language_only / combined / strict_reviewer
- 输出保存到 `storage/outputs/{task_id}/`
- 原始 docx 永不修改（MD5 hash 验证）
- 后端测试：`114 passed`

---

## Phase 4 Completed

- `LLMClient` 抽象基类
- `MockLLMClient`：默认开启，不调用外部 API
- `LLMFactory`：mock client 工厂
- `prompt_builder`：学术语言审校 prompt
- `language_review_engine`：逐段语言审校
- `result_validator`：结果校验
- 后端测试：`82 passed`

---

## Phase 3 Completed

- `format_rule_engine.py`：基于 `academic_cn.json` 模板检查格式
- body 段落：字号、字体、首行缩进、行距
- heading / figure_caption / table_caption / reference 检查
- 样式继承导致字段为空时不误报
- 后端测试：`51 passed`

---

## Phase 2 Completed

- `document_parser.py`：`parse_docx()` 提取段落、runs、格式、raw_xml
- 公式检测：XML 中 `oMath/oMathPara/m:oMath/m:oMathPara`
- 图片/表格检测
- `paragraph_classifier.py`：9 种段落类型识别 + `decide_should_process`
- 参考文献章节上下文追踪
- 后端测试：`32 passed`

---

## Phase 1 Completed

- 完整项目骨架：CLAUDE.md、README.md、docs、backend、frontend
- FastAPI 基础结构 + `/api/health`
- `enums.py`：ParagraphType / ReviewMode / ReviewStrength / TaskStatus / RiskLevel / LanguageIssueType
- 所有 Pydantic schema 文件
- SQLAlchemy models：documents / review_tasks / paragraphs / review_results / format_issues / output_files
- `docker-compose.yml`、`.env.example`、`requirements.txt`、Dockerfile
- `academic_cn.json` 格式模板
- 前端最小骨架
- 后端测试：`1 passed`

---

## Critical Constraints（始终有效）

- 每轮开始前必须先阅读 CLAUDE.md
- 不要改变已有 schemas / enums
- 不要重构已经可运行的代码
- 后端 import 路径统一使用 `from app.xxx import ...`
- CLI 工具统一从 backend 目录运行
- Pydantic list 默认值必须使用 `Field(default_factory=list)`
- MVP output_mode 固定为 appendix
- 原始 docx 永不修改
- 公式段默认跳过
- MVP 只审校 paragraph_type=body 的段落
- CLI、API、Worker 共用同一个 pipeline
- 不做 Word comments / Track Changes / Word 插件
