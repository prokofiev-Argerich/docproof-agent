# DocProof Agent Work Log

## Current Phase
第 1 轮已完成并验收通过。
第 2 轮已完成并验收通过。
第 3 轮已完成并验收通过。
第 4 轮已完成并验收通过。
第 5 轮已完成并验收通过。
第 6 轮 Phase 6A 已完成（上传 + 创建任务 + 查询状态）。
第 6 轮 Phase 6B 已完成（Celery worker + 任务入队 + worker 测试）。
第 6 轮 Phase 6C 已完成（DB persistence 实现与测试验证）。
第 6 轮 Phase 6D 已完成（下载接口 + 安全校验 + 下载测试）。Phase 6 未整体完成，待最终验收。
第 7 轮已完成并验收通过。
第 8 轮 Phase 8A 已完成（Logic Schema + Outline Builder + Summarizer）。Phase 8 未整体完成。
第 8 轮 Phase 8B 已完成（Global Logic Review Engine）。Phase 8 未整体完成。
第 8 轮 Phase 8C 已完成（Strict Critic + Risk Calibrator）。Phase 8 未整体完成。



## Next Phase

- Phase 8B：实现 `global_logic_review_engine`，基于 outline 和 summaries 检查全文结构逻辑问题。
- Phase 8C：实现 `strict_critic_agent` 和 `risk_calibrator`。
- Phase 8D：在前置能力稳定后，再接入 pipeline / output / API / frontend。


## Phase 8A Completed

- 新增 `backend/app/schemas/logic.py`，定义 Phase 8 结构逻辑相关数据模型：
  - `HeadingNode`
  - `DocumentOutline`
  - `ParagraphSummaryItem`
  - `SectionSummary`
  - `ChapterSummary`
  - `DocumentLogicContext`
- 新增 `backend/app/services/outline_builder.py`：
  - 实现 `build_outline()`
  - 从 `ParsedParagraph` 列表构建标题树
  - 支持英文 `Heading` 和中文 `标题` 样式识别
  - 回填 `ParsedParagraph.chapter_title` 和 `ParsedParagraph.section_title`
  - 不修改 `paragraph_type`、`should_process`、`skip_reason`
- 新增 `backend/app/services/summarizer.py`：
  - 实现 `build_summaries()`
  - 生成段落、小节、章节、全文四级摘要
  - 只摘要 `paragraph_type=BODY` 且 `should_process=True` 的正文段落
  - 不处理 formula、reference、code、empty、figure_caption、table_caption
- 新增 Logic LLM mock 基础设施：
  - `backend/app/services/llm/logic_base.py`
  - `backend/app/services/llm/mock_logic_client.py`
  - `backend/app/services/llm/logic_factory.py`
- 新增测试：
  - `backend/tests/test_outline_builder.py`
  - `backend/tests/test_mock_logic_client.py`
  - `backend/tests/test_summarizer.py`
- Phase 8A 只新增文件，没有修改已有业务文件。
- 未接入 pipeline。
- 未修改 output generators。
- 未修改 API、Worker、DB、Frontend。
- 未修改既有 schemas、enums、pipeline contract。
- 未改变 appendix 输出策略。

## Phase 8A Validation

- `py_compile` 通过：Phase 8A 新增 6 个源文件全部通过。
- 新增测试 40 个：
  - outline builder 测试 21 个
  - mock logic client 测试 11 个
  - summarizer 测试 8 个
- 全量后端测试通过：`185 passed, 0 failed`。


## Phase 8B Completed

- 新增 `backend/app/services/global_logic_review_engine.py`：
  - 实现 standalone 全局结构逻辑审查引擎；
  - 输入 `DocumentLogicContext`；
  - 输出 `GlobalLogicReviewResult`；
  - 本阶段不接入 pipeline；
  - 本阶段不修改 output generators、API、Worker、DB、Frontend。
- 扩展 `backend/app/schemas/logic.py`：
  - 新增 `LogicIssue`；
  - 新增 `GlobalLogicReviewResult`；
  - 复用已有 `RiskLevel`；
  - 不修改 Phase 8A 已有模型字段语义。
- 新增 `backend/tests/test_global_logic_review_engine.py`：
  - 覆盖 empty context；
  - missing outline；
  - weak structure；
  - missing abstract / introduction / conclusion；
  - missing method section；
  - missing evidence section；
  - overstrong conclusion；
  - heading content mismatch；
  - healthy structure；
  - 多 issue 组合；
  - list default factory 行为。
- Phase 8B 仅实现 rule-based / mock-style standalone engine。
- 未修改 pipeline。
- 未修改 output generators。
- 未修改 enums。
- 未修改 API、Worker、DB、Frontend。
- 未修改 CLAUDE.md。

## Phase 8B Validation

- `py_compile` 通过：
  - `backend/app/schemas/logic.py`
  - `backend/app/services/global_logic_review_engine.py`
- `pytest tests/test_global_logic_review_engine.py`：`15 passed`
- 后端全量测试：`200 passed, 0 failed`
- 无新增 warning。

## Phase 8C Completed

- 新增 `backend/app/services/strict_critic_agent.py`：
  - 实现 rule-based 严格审稿人检查；
  - 重点检查证据不足、结论过强、方法细节不足、章节逻辑断裂、高风险问题放大等；
  - 不接真实 LLM；
  - 不接 pipeline；
  - 不修改输出生成器。
- 新增 `backend/app/services/risk_calibrator.py`：
  - 实现风险校准；
  - 支持高置信度问题升级；
  - 支持低置信度问题限制；
  - 避免盲目把所有问题升为 HIGH。
- 扩展 `backend/app/schemas/logic.py`：
  - 新增 `StrictCriticFinding`
  - 新增 `StrictCriticResult`
  - 新增 `RiskCalibrationResult`
- 新增测试：
  - `backend/tests/test_strict_critic_agent.py`
  - `backend/tests/test_risk_calibrator.py`
- Phase 8C 仅新增 standalone 严格审稿人和风险校准能力。
- 未修改 pipeline。
- 未修改 output generators。
- 未修改 API、Worker、DB、Frontend。
- 未修改 enums。
- 未修改 CLAUDE.md。

## Phase 8C Validation

- `py_compile` 通过：
  - `backend/app/schemas/logic.py`
  - `backend/app/services/strict_critic_agent.py`
  - `backend/app/services/risk_calibrator.py`
- 新增测试 34 个：
  - strict critic 测试 17 个
  - risk calibrator 测试 17 个
- 后端全量测试通过：`234 passed, 0 failed`。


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
- HTML report 新增：
  - 结构逻辑审查
  - 严格审稿人意见
  - 风险校准摘要
- Review DOCX 附录新增“结构逻辑与深度审查”。
- Review XLSX 新增“逻辑审查与风险校准”工作表。
- 修复 output path 不一致导致下载 404 的问题：
  - pipeline 改为使用 `settings.STORAGE_OUTPUTS_DIR`
  - output generator、OutputFile.file_path、downloads.py 安全校验路径保持一致

## Phase 8D Validation

- 后端全量测试通过。
- 前端 production build 通过。
- 手动 E2E 验证：
  - 上传 `.docx`
  - 创建 combined 审校任务
  - 等待任务完成
  - 下载 docx / xlsx / html
  - 检查 Phase 8 内容进入输出文件




# Historical Phase Archive
## Phase 6A Completed
- 实现 db/session.py：_build_engine 支持 SQLite（check_same_thread=False）和 PostgreSQL（pool_pre_ping=True）。
- 实现 get_db dependency（已有，本轮增加 Session 类型注解）。
- 实现 POST /api/files/upload：只接受 .docx，安全化文件名，保存到 storage/uploads/{doc_id}/，创建 documents 记录，返回 document_id/filename/file_size。
- 实现 POST /api/tasks：校验 document_id 存在，校验 split_mode/formula_mode/output_mode 只接受 MVP 值（paragraph/skip/appendix），不支持的值返回 501，创建 review_tasks 记录，返回 task_id/status。
- 实现 GET /api/tasks/{task_id}：返回 task_id/status/total_paragraphs/processed_paragraphs/skipped_paragraphs/failed_paragraphs/progress，不存在返回 404。
- 更新 main.py：注册 /api/health、/api/files、/api/tasks 路由。
- 实现 test_api_files_tasks.py，11 个测试全部通过。
- 测试使用 SQLite in-memory + StaticPool，不依赖 PostgreSQL。
- 未修改 schemas、enums、CLAUDE.md、requirements.txt。
- 未调用 pipeline、LLM、Celery。
- 未实现下载接口、worker、前端。
- import 路径统一使用 from app.xxx import ...

## Phase 6A Validation
- py_compile 通过：session.py、files.py、tasks.py、main.py、test_api_files_tasks.py 无语法错误。
- pytest tests/ -v：125 passed（第 1-5 轮 114 + 第 6A 轮 11）。
- 未改变任何数据契约。

## Phase 6B Completed
- 新增 app/workers/celery_app.py：Celery app 配置，使用 Redis broker，JSON 序列化，autodiscover_tasks。
- 新增 process_review_task Celery task（bind=True，name="process_review_task"）。
- 新增 _execute helper：加载 ReviewTask → 标记 parsing → 加载 Document → 构造 ReviewConfig → 调用 run_review_pipeline → 保存 OutputFile 记录 → 更新任务统计 → 标记 completed；异常时调用 _fail 标记 failed。
- POST /api/tasks 创建任务后调用 process_review_task.delay(task_id) 入队。
- 新建任务初始状态从 created 改为 queued。
- 更新 test_api_files_tasks.py：mock Celery .delay()，状态断言从 created 改为 queued。
- 新增 tests/test_celery_worker.py，包含 5 个 worker 测试：happy path 完成、output_files 创建、task 不存在、document 不存在、pipeline 异常。
- 修复测试 fixture 中无效 enum 值：review_mode="language" → ReviewMode.LANGUAGE_ONLY.value，review_strength="normal" → ReviewStrength.STANDARD.value。
- 后端完整测试通过：130 passed（第 1-5 轮 114 + 第 6A 轮 11 + 第 6B 轮 5）。
- 未修改 schemas、enums、CLAUDE.md、requirements.txt。
- 未改变 pipeline contract。
- import 路径统一使用 from app.xxx import ...

## Phase 6B Validation
- py_compile 通过：celery_app.py、workers/tasks.py、api/routes/tasks.py、test_celery_worker.py 无语法错误。
- pytest tests/ -q：130 passed。
- git diff --stat 只含 4 个修改文件 + 1 个新增文件。
- 未改变任何数据契约。

## Phase 6C Completed
- app/workers/tasks.py 已实现 pipeline result DB persistence。
- 持久化 paragraphs：将 pipeline 返回的 ParsedParagraph 写入 paragraphs 表。
- 持久化 format_issues：将 pipeline 返回的 FormatIssue 写入 format_issues 表。
- 持久化 review_results：将 pipeline 返回的 LanguageReviewResult 写入 review_results 表。
- 建立 paragraph_uid -> paragraph_id 关联。
- 更新 documents 统计字段：paragraph_count、word_count、has_formula、has_table、has_image。
- pipeline exception 时任务进入 FAILED，且不留下半完成 records。
- persistence 过程中异常会 rollback，并进入 FAILED。
- format_issue unknown paragraph_uid 允许 paragraph_id=None（graceful 降级）。
- review_result unknown paragraph_uid 会 raise，并使任务 FAILED，避免静默丢失审校结果。
- tests/test_celery_worker.py 已恢复并扩展为 3 个测试类、12 个 worker 测试：
  - TestExecuteHappyPath（3 tests）：任务完成、output_files 创建、task stats 更新。
  - TestExecuteFailures（3 tests）：task not found、document not found、pipeline exception。
  - TestDBPersistence（6 tests）：paragraphs 持久化、format_issues 持久化、review_results 持久化、document stats 更新、unknown format_issue uid graceful、unknown review_result uid strict。
- 后端完整测试通过：137 passed, 0 failed（第 1-5 轮 114 + 第 6A 轮 11 + 第 6C 轮 12）。
- 未修改 schemas、enums、models、pipeline、CLAUDE.md、README.md。

## Phase 6C Validation
- `python -m pytest tests/test_celery_worker.py -q -vv --tb=short`：12 passed。
- `python -m pytest tests -q`：137 passed。
- 完整后端测试结果：137 passed, 0 failed。

## Phase 6D Completed
- 实现 GET /api/tasks/{task_id}/downloads：查询 task 的 output_files，返回文件列表。
- 实现 GET /api/files/download/{file_id}：根据 file_id 下载结果文件。
- 使用 Path.resolve() + relative_to() 做 storage/outputs 边界校验，不使用字符串 startswith。
- 安全拒绝统一返回 404，不泄露路径信息。
- task 不存在返回 404。
- task 存在但无 output files 时返回 {"files": []}。
- OutputFile 不存在返回 404。
- DB 有记录但磁盘文件不存在返回 404。
- 正常下载使用 FileResponse，根据扩展名设置 media_type（.docx/.xlsx/.html，fallback octet-stream）。
- downloads.py 定义单个 router，包含两个端点，main.py 挂在 /api prefix 下。
- outputs dir 来源：settings.STORAGE_OUTPUTS_DIR（config.py 已有配置，复用）。
- 新增 8 个下载接口测试：
  - test_task_downloads_not_found：task 不存在 → 404。
  - test_task_downloads_empty：task 存在无文件 → {"files": []}。
  - test_task_downloads_success：有 output files → 正确返回列表。
  - test_download_file_not_found：file_id 不存在 → 404。
  - test_download_file_disk_missing：DB 有记录磁盘无文件 → 404。
  - test_download_file_success：正常下载 → 200 + 文件内容 + content-disposition。
  - test_download_file_path_traversal：../ 路径穿越 → 404。
  - test_download_file_outside_storage：storage/outputs 外路径 → 404。
- Phase 6D 修改文件：
  - backend/app/api/routes/downloads.py（重写，原为 TODO 注释）。
  - backend/app/main.py（新增 downloads router 注册）。
  - backend/tests/test_api_files_tasks.py（新增 outputs dir monkeypatch + 8 个测试）。
- 未修改 schemas、enums、models、pipeline、workers/tasks.py、CLAUDE.md、README.md。

## Phase 6D Validation
- `python -m pytest tests/test_api_files_tasks.py -q -vv --tb=short`：19 passed。
- `python -m pytest tests -q`：145 passed。
- 完整后端测试结果：145 passed, 0 failed（第 1-5 轮 114 + 第 6A 轮 11 + 第 6C 轮 12 + 第 6D 轮 8）。

## Phase 6 Remaining
第 6 轮尚未完成的内容：

- Phase 6 完整验收。

## Phase 7 Completed
- 实现前端首页 `/`：
  - 上传 `.docx`
  - 上传成功后展示审校配置
  - 创建任务后跳转任务进度页
- 实现 `FileUpload` 组件：
  - 文件选择 / 拖拽上传
  - `.docx` 客户端校验
  - loading 和错误提示
- 实现 `ReviewConfigForm`：
  - review_mode
  - review_strength
  - MVP 固定 split_mode=paragraph、formula_mode=skip、output_mode=appendix
- 实现任务进度页 `/tasks/[taskId]`：
  - 轮询任务状态
  - 进度条
  - completed / partial_completed 后跳转结果页
  - failed / cancelled 时显示错误
- 实现结果页 `/tasks/[taskId]/result`：
  - 查询下载文件
  - 展示 review_docx / review_table / report
  - 生成下载链接
- 实现前端 API 封装：
  - uploadFile
  - createTask
  - getTaskStatus
  - getDownloads
  - getDownloadUrl
- 实现前端类型定义和状态中文映射
- 在 `backend/app/main.py` 添加最小 CORS 支持：
  - http://localhost:3000
  - http://127.0.0.1:3000
- 未新增 npm 依赖
- 未修改 schemas / enums / models / pipeline / worker
- 未实现登录、复杂审稿 UI、Word 插件、结构逻辑审查或严格审稿人模式

## Phase 7 Validation
- frontend `npm run build` 通过
- build 生成路由：
  - `/`
  - `/tasks/[taskId]`
  - `/tasks/[taskId]/result`
- backend pytest 结果：`145 passed, 126 warnings`
- warnings 均为既有 `datetime.utcnow()` 弃用警告，非本轮引入

## Phase 1 Completed
- 创建完整项目骨架。
- 创建 CLAUDE.md、README.md、docs 文档。
- 创建 backend FastAPI 基础结构。
- 创建 /api/health 健康检查接口。
- 创建 backend/app/core/enums.py。
- 已包含 LanguageIssueType 枚举。
- 创建所有 Pydantic schema 文件。
- 所有 Pydantic list 字段均使用 Field(default_factory=list)。
- 创建 SQLAlchemy models 文件，包含 documents、review_tasks、paragraphs、review_results、format_issues、output_files。
- 创建 docker-compose.yml、.env.example、requirements.txt、backend Dockerfile。
- 创建 academic_cn.json，并使用固定 MVP 模板。
- 创建 frontend 最小骨架。
- 创建测试文件。
- pytest tests/ -v 已通过，结果为 1 passed。

## Phase 1 Validation
- health 路径固定为 /api/health。
- README、测试、FastAPI route、API 文档中的 health 路径一致。
- backend 目录中没有 from backend.app 或 import backend.app。
- 后端 import 路径统一使用 from app.xxx import ...
- LanguageIssue.issue_type 使用 LanguageIssueType。
- 第 1 轮没有实现 docx 解析、LLM、格式检查、输出文件生成、复杂前端。
- 第 1 轮未修改 CLAUDE.md。
- 第 1 轮未改变数据契约。

## Phase 2 Completed
- 实现 document_parser.py：parse_docx(file_path) -> list[ParsedParagraph]。
- 使用 python-docx + lxml 解析 .docx 文件。
- 提取 uid、index、text、style_name、raw_xml、runs、paragraph_format。
- 检测 has_formula（XML 中 oMath/oMathPara/m:oMath/m:oMathPara）。
- 检测 has_image（a:blip/wp:inline/wp:anchor/v:imagedata）。
- 检测 has_table（w:tbl）。
- 实现 paragraph_classifier.py：classify_paragraphs + decide_should_process。
- 分类优先级：empty > formula > heading > figure_caption > table_caption > reference > code > body > unknown。
- 参考文献章节上下文追踪：进入参考文献标题后，后续段落标记为 reference，直到遇到下一个 heading。
- should_process 规则：body=true，其余均 false 并设置 skip_reason。
- 实现 inspect_docx.py CLI 工具。
- 实现 test_paragraph_classifier.py，32 个测试全部通过。
- 未修改 schemas、enums、CLAUDE.md。
- 未修改 requirements.txt。
- 未接数据库、API、LLM。

## Phase 2 Validation
- pytest tests/ -v：32 passed（含第 1 轮 test_health 1 passed + 第 2 轮 31 passed）。
- 测试覆盖：empty、formula（4 种 XML 变体）、heading（含中文标题样式）、figure_caption、table_caption、reference（含章节上下文）、code、body、should_process 全部类型。
- import 路径统一使用 from app.xxx import ...
- 未改变任何数据契约。

## Phase 3 Completed
- 实现 format_rule_engine.py：run_format_checks(paragraphs, template_path) -> list[FormatIssue]。
- 加载 academic_cn.json 模板，按段落类型分发检查。
- body 段落检查：字号、中英文字体、首行缩进、行距。
- heading 段落检查：style_name 是否包含 Heading 或标题关键词。
- figure_caption 段落检查：文本是否匹配图题 pattern。
- table_caption 段落检查：文本是否匹配表题 pattern。
- reference 段落检查：编号连续性（[1][2][3] 跳号检测）。
- formula 段落：跳过，不检查。
- 样式继承导致字段为空时不误报。
- severity 使用 RiskLevel.LOW 或 MEDIUM，不使用 HIGH/CRITICAL。
- 实现 check_format.py CLI 工具。
- 实现 test_format_rule_engine.py，19 个测试全部通过。
- 未修改 schemas、enums、CLAUDE.md、requirements.txt。
- academic_cn.json 未修改（第 1 轮已创建且内容符合要求）。
- 未接数据库、API、LLM。

## Phase 3 Validation
- py_compile 通过：format_rule_engine.py、check_format.py 无语法错误。
- pytest tests/ -v：51 passed（第 1 轮 1 + 第 2 轮 31 + 第 3 轮 19）。
- git diff --name-only 只含 format_rule_engine.py、check_format.py、test_format_rule_engine.py。
- import 路径统一使用 from app.xxx import ...
- 未改变任何数据契约。

## Critical Constraints
- 每轮开始前必须先阅读 CLAUDE.md。
- 不要改变已有 schemas。
- 不要改变已有 enums。
- 不要重构已经可运行的代码。
- 后端 import 路径统一使用 from app.xxx import ...
- CLI 工具统一从 backend 目录运行，例如：
  cd backend
  python -m app.utils.inspect_docx ../path/to/file.docx
- Pydantic list 默认值必须使用 Field(default_factory=list)。
- MVP output_mode 固定为 appendix。
- 原始 docx 永不修改。
- 公式段默认跳过。
- MVP 只审校 paragraph_type=body 的段落。
- CLI、API、Worker 后续必须共用同一个 pipeline。
- 不要擅自修改 requirements.txt；如确需新增依赖，必须先说明原因并等待确认。

## Phase 4 Completed
- 实现 LLMClient 抽象基类：backend/app/services/llm/base.py。
- 实现 MockLLMClient：backend/app/services/llm/mock_client.py。
- 实现 LLM factory：backend/app/services/llm/factory.py。
- 实现 prompt_builder：backend/app/services/prompt_builder.py。
- 实现 language_review_engine：backend/app/services/language_review_engine.py。
- 实现 result_validator：backend/app/services/result_validator.py。
- 实现 review_language.py CLI：backend/app/utils/review_language.py。
- 实现 test_mock_language_review.py，31 个测试全部通过。
- 只处理 paragraph_type=body 且 should_process=true 的段落。
- formula、reference、code、empty、heading、figure_caption、table_caption、unknown 均跳过。
- 未修改 schemas、enums、CLAUDE.md、requirements.txt。
- 未接真实 LLM、数据库、API、pipeline、Celery、前端、输出文件。

## Phase 4 Validation
- py_compile 通过：第 4 轮 7 个源文件无语法错误。
- pytest tests/ -v：82 passed（第 1 轮 1 + 第 2 轮 31 + 第 3 轮 19 + 第 4 轮 31）。
- git diff 范围只包含第 4 轮允许文件。
- import 路径统一使用 from app.xxx import ...
- 没有 from backend.app 或 import backend.app。
- 未改变任何数据契约。

## Phase 5 Completed
- 实现 run_review_pipeline：backend/app/services/pipeline.py。
- 实现 review_docx_generator：backend/app/services/output/review_docx_generator.py。
- 实现 review_table_generator：backend/app/services/output/review_table_generator.py。
- 实现 html_report_generator：backend/app/services/output/html_report_generator.py。
- 实现 generate_review.py CLI：backend/app/utils/generate_review.py。
- 实现 test_pipeline.py，16 个测试全部通过。
- 实现 test_output_generators.py，16 个测试全部通过。
- pipeline 复用已有能力：parse_docx → classify_paragraphs → decide_should_process → run_format_checks → run_language_review → generate outputs。
- 根据 review_mode 分发：format_only 只跑格式检查，language_only 只跑语言审校，combined 两者都跑，strict_reviewer 抛出 NotImplementedError。
- review_docx 使用 appendix 模式：复制原始 docx，在末尾追加"AI 审校建议附录"。
- review_table 使用 openpyxl，15 列表头，每段一行。
- html_report 使用纯字符串拼接，UTF-8 编码，包含统计卡片和前 20 个高风险段落。
- 输出文件保存到 storage/outputs/{task_id}/。
- 原始 docx 永不修改（测试中通过 MD5 hash 验证）。
- 未修改 schemas、enums、CLAUDE.md、requirements.txt。
- 未接数据库、API route、Celery、前端、真实 LLM。
- 没有 from backend.app 或 import backend.app。

## Phase 5 Validation
- py_compile 通过：pipeline.py、review_docx_generator.py、review_table_generator.py、html_report_generator.py、generate_review.py 无语法错误。
- pytest tests/ -v：114 passed（第 1 轮 1 + 第 2 轮 31 + 第 3 轮 19 + 第 4 轮 31 + 第 5 轮 32）。
- git diff 范围只包含第 5 轮允许文件。
- import 路径统一使用 from app.xxx import ...
- 未改变任何数据契约。



## Phase 6 Goals
第 6 轮目标：

- 文件上传接口（POST /api/files/upload）；
- 创建审校任务接口（POST /api/tasks）；
- 查询任务状态接口（GET /api/tasks/{task_id}）；
- 查询下载文件接口（GET /api/tasks/{task_id}/downloads）；
- 下载结果文件接口（GET /api/files/download/{file_id}）；
- Celery worker 调用 run_review_pipeline；
- 将 document、task、paragraph、format_issue、review_result、output_file 写入数据库。

## Phase 6 Forbidden
第 6 轮禁止做以下内容：

- 不实现前端页面；
- 不修改 schemas；
- 不修改 enums；
- 不修改 CLAUDE.md；
- 不改变 pipeline contract；
- 不接真实 LLM 作为必要条件；
- 不改变 appendix 输出策略；
- 不做当前阶段范围之外的功能。

## Next Session Instructions
新会话开始时，必须先阅读：
- CLAUDE.md
- docs/WORK_LOG.md

然后先复述：
1. 当前阶段；
2. 第 1-5 轮完成状态；
3. 第 6 轮目标；
4. 第 6 轮允许修改的文件；
5. 第 6 轮禁止事项；
6. 是否需要改变任何 schema 或 enum。

在用户确认前，不要写代码。
