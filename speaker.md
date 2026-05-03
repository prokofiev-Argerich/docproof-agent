# DocProof Agent 系统讲解稿

> 面向演示场景，建议配合前端页面边操作边讲，全程约 8-10 分钟。

---

## 1. 一句话介绍这个系统

DocProof Agent 是一个面向 `.docx` 长篇学术论文和报告的智能预审系统。

- **解决什么问题**：学生或研究人员写完毕业论文、技术报告后，往往不知道自己的文档在格式规范、学术表达、结构逻辑上有没有问题。这个系统就是替他们做一轮"AI 预审"。
- **用户上传什么**：直接上传 Word 文档（`.docx`）。
- **系统做什么**：解析文档结构、识别段落类型、保护公式段、检查格式、审校语言、审查全文结构逻辑，并模拟严格审稿人挑刺。
- **最后输出什么**：生成三个文件——带审校附录的 Word 文档、逐段对照的 Excel 表、汇总统计的 HTML 报告。
- **为什么不是简单的"AI 改 Word"**：系统从不修改用户原文，只做审查和建议；所有输出都是独立的新文件；并且采用"规则引擎 + LLM 审校 + 结构逻辑审查"分层架构，不是让大模型直接改写全文。

---

## 2. 整体架构图文字版

```
用户浏览器
    ↓
Next.js 前端（上传 / 配置 / 进度 / 下载）
    ↓  HTTP
FastAPI 后端 API
    ↓  读写
PostgreSQL 数据库（任务 / 文档 / 结果持久化）
    ↓  入队
Redis（Celery 任务队列）
    ↓  消费
Celery Worker
    ↓  调用
统一 Pipeline（run_review_pipeline）
    ↓
├── parse_docx          解析 Word 结构
├── classify_paragraphs  识别段落类型
├── decide_should_process 决定哪些段落需要审校
├── run_format_checks    规则引擎检查格式
├── run_language_review  mock LLM 语言审校
├── Phase 8 结构逻辑     大纲 / 摘要 / 全局逻辑 / 严格审稿 / 风险校准
└── generate_outputs     生成 docx / xlsx / html
    ↓
storage/outputs/{task_id}/
    ↓
前端下载展示
```

**每一层职责**：

- **Next.js 前端**：只做三件事——上传文件、展示任务进度、提供下载入口。不碰 docx 解析，不做任何文档处理逻辑。
- **FastAPI 后端**：接收上传、校验参数、创建任务、查询状态、安全地提供文件下载。业务逻辑全部下沉到 services，不在 route 里写。
- **PostgreSQL**：持久化所有任务、文档、段落、审校结果和输出文件记录。即使服务重启，任务状态不丢失。
- **Redis + Celery**：把耗时的审校流程做成异步任务。用户上传后秒级返回任务 ID，后端慢慢处理，前端轮询进度即可。
- **Pipeline**：唯一核心入口 `run_review_pipeline`，CLI / API / Worker 都走这里，保证同一套逻辑。

---

## 3. 前端用了什么

- **Next.js**（App Router）
- **TypeScript**
- **Tailwind CSS**

**三个页面**：

| 路由 | 作用 |
|------|------|
| `/` | 首页：上传 docx → 进入配置 |
| `/tasks/[taskId]` | 进度页：轮询任务状态，显示进度条 |
| `/tasks/[taskId]/result` | 结果页：展示下载文件列表 |

**主要组件**：

- **FileUpload**：拖拽上传，客户端校验 `.docx`，调用 `POST /api/files/upload`。
- **ReviewConfigForm**：选择审校模式（综合 / 仅格式 / 仅语言）和审校力度（温和 / 标准 / 严格），调用 `POST /api/tasks`。
- **TaskProgress**：每 3 秒轮询 `GET /api/tasks/{task_id}`，显示状态、进度百分比、处理段数。
- **ResultTabs / DownloadPanel**：查询 `GET /api/tasks/{task_id}/downloads`，渲染下载链接。

前端的核心原则：**不直接处理 docx**，只负责上传、轮询、展示。

---

## 4. 后端用了什么

| 技术 | 用途 |
|------|------|
| Python 3.11 + FastAPI | API 服务 |
| Pydantic | 请求校验、数据契约 |
| SQLAlchemy | ORM，操作 PostgreSQL |
| Celery + Redis | 异步任务队列 |
| python-docx / lxml | 解析 Word 文档结构和 XML |
| openpyxl | 生成 Excel 对照表 |
| mock LLM / rule-based | 当前语言审校和结构逻辑的实现方式 |

当前没有接入真实大模型 API，所有审校能力由 `MockLLMClient` 和规则引擎完成。架构上预留了真实 LLM 的接口，下一阶段的 Phase 9 会接入 OpenAI / Claude / DeepSeek 等。

---

## 5. 数据库用了什么，存了什么

一共 6 张表：

### documents（文档表）
- **代表什么**：用户上传的原始文件。
- **谁写入**：`POST /api/files/upload` 时写入。
- **后续哪里用**：Worker 执行时根据 `document_id` 找到文件路径，开始解析；同时记录段落数、字数、是否含公式/表格/图片等统计信息。

### review_tasks（任务表）
- **代表什么**：一次审校任务。
- **谁写入**：`POST /api/tasks` 时创建，初始状态 `queued`。
- **后续哪里用**：Worker 读取任务配置执行 pipeline；前端轮询查询进度；任务完成后标记 `completed` 或 `failed`。

### paragraphs（段落表）
- **代表什么**：解析后的所有段落。
- **谁写入**：Worker 执行 pipeline 后，将 `ParsedParagraph` 持久化。
- **后续哪里用**：关联 `review_results` 和 `format_issues`；支持按段落精确查询审校结果。

### review_results（语言审校结果表）
- **代表什么**：每个被审校段落的语言分析结果。
- **谁写入**：Worker 将 pipeline 的 `LanguageReviewResult` 写入。
- **后续哪里用**：生成输出文件时提供逐段修改建议；JSON 字段存储 issues、suggestions、reasons 等。

### format_issues（格式问题表）
- **代表什么**：规则引擎发现的格式违规。
- **谁写入**：Worker 将 `FormatIssue` 写入。
- **后续哪里用**：汇总到 HTML 报告和 Excel 对照表。

### output_files（输出文件表）
- **代表什么**：系统生成的三个结果文件的元信息。
- **谁写入**：Worker 在 pipeline 完成后写入。
- **后续哪里用**：`GET /api/tasks/{task_id}/downloads` 返回文件列表；`GET /api/files/download/{file_id}` 做路径安全校验后提供下载。

---

## 6. 参数是怎么传递的

### 6.1 上传文件参数流

```
前端选择 .docx
  → POST /api/files/upload（FormData 传 file）
  → 后端保存到 storage/uploads/{document_id}/{safe_filename}
  → 创建 documents 记录
  → 返回 { document_id, filename, file_size }
```

关键参数说明：

- `file`：原始文件流。
- `document_id`：后端生成的 UUID，作为文件目录名和数据库主键。
- `original_filename`：保留原始文件名，用于后续展示和输出文件命名。
- `file_path`：磁盘绝对路径，Worker 执行时直接读取。
- `file_size`：文件大小，返回给前端展示。

### 6.2 创建任务参数流

前端传参：

```json
{
  "document_id": "uuid",
  "review_mode": "combined",
  "review_strength": "standard",
  "split_mode": "paragraph",
  "formula_mode": "skip",
  "output_mode": "appendix",
  "style_template_id": "academic_cn",
  "glossary": []
}
```

后端处理：

1. 校验 `document_id` 存在；
2. 校验 MVP 支持的模式：`split_mode=paragraph`、`formula_mode=skip`、`output_mode=appendix`，不支持返回 `501`；
3. 创建 `review_tasks` 记录，状态设为 `queued`；
4. 调用 `process_review_task.delay(task_id)` 推入 Celery；
5. 返回 `{ task_id, status: "queued" }`。

### 6.3 Worker 参数流

```
Celery 消费任务（task_id）
  → 查 review_tasks 表获取配置
  → 查 documents 表获取 file_path / original_filename
  → 构造 ReviewConfig（模式、力度、术语表等）
  → 调用 run_review_pipeline(task_id, file_path, original_filename, config)
```

为什么要统一入口？

> CLAUDE.md 明确规定：CLI、API、Worker 必须共用同一套 pipeline。这样无论用户是通过命令行、前端页面还是后台 worker 触发，执行逻辑完全一致，避免维护多套代码。

### 6.4 Pipeline 内部参数流

```
1. parse_docx(file_path)
   → list[ParsedParagraph]

2. classify_paragraphs(paragraphs)
   → 识别 body / heading / formula / figure_caption / table_caption / reference / code / empty

3. decide_should_process(paragraphs)
   → 只有 body 段 should_process=true，公式/参考文献/代码/空段等跳过

4. run_format_checks(paragraphs)
   → list[FormatIssue]（基于 academic_cn.json 模板）

5. run_language_review(paragraphs, review_strength, glossary)
   → list[LanguageReviewResult]（mock LLM 逐段审校）

6. validate_results
   → 校验结果完整性

7. Phase 8（仅在 combined 模式下执行）
   ├── build_outline(paragraphs)           → DocumentOutline
   ├── build_summaries(paragraphs, outline) → DocumentLogicContext
   ├── run_global_logic_review(context)    → GlobalLogicReviewResult
   ├── run_strict_critic(context, logic)   → StrictCriticResult
   └── calibrate_risks(logic_issues, strict_findings) → RiskCalibrationResult

8. generate_review_docx(...)      → docx 路径
9. generate_review_table_xlsx(...) → xlsx 路径
10. generate_html_report(...)     → html 路径
11. 返回 ReviewPipelineResult
```

核心中间数据：

- `paragraphs`：贯穿全流程的段落结构数据；
- `format_issues`：格式检查结果；
- `language_results`：语言审校结果；
- `logic_context / global_logic_result / strict_critic_result / risk_calibration_result`：Phase 8 结构逻辑与深度审查结果。

### 6.5 输出文件参数流

```
pipeline 生成三个文件
  → worker 将路径写入 output_files 表

前端 GET /api/tasks/{task_id}/downloads
  → 返回 [{ type, filename, download_url }]

前端点击下载
  → GET /api/files/download/{file_id}
  → 后端做路径安全校验（resolved path 必须在 storage/outputs 内）
  → FileResponse 返回真实文件
```

安全设计说明：

- 使用 `file_id`（UUID）而不是直接暴露文件路径，防止用户猜解他人文件；
- 后端用 `Path.resolve()` + `relative_to()` 做路径边界校验，任何路径穿越请求都返回 404；
- 输出目录固定为 `storage/outputs/{task_id}/`，和上传目录隔离。

---

## 7. review_mode 的行为

| review_mode | 格式检查 | 语言审校 | Phase 8 结构逻辑 |
|---|---|---|---|
| `format_only` | 是 | 否 | 否 |
| `language_only` | 否 | 是 | 否 |
| `combined` | 是 | 是 | 是 |
| `strict_reviewer` | 保留枚举 | 保留枚举 | 当前未作为独立模式启用 |

说明：

- Phase 8（大纲构建、章节摘要、全局逻辑审查、严格审稿人、风险校准）**只在 `combined` 模式下执行**；
- `strict_reviewer` 目前调用会抛出 `NotImplementedError`，属于后续高级功能预留；
- 当前版本中，"严格审稿人"的检查能力已经作为 `combined` 模式下的附加分析输出，用户无需单独选择该模式即可看到相关结果。

---

## 8. 输出文件分别是什么

### AI_review.docx
- **原文完整复制**，不做任何修改；
- 在文档末尾追加"AI 审校建议附录"，按 `paragraph_uid` 列出每段的原文、修改建议、问题类型、风险等级；
- Phase 8 接入后，附录末尾还会追加"结构逻辑与深度审查"板块；
- 目前**不使用 Word 批注、不使用 Track Changes**，以最稳定的方式避免破坏原文格式。

### AI_review_table.xlsx
- **逐段审校对照表**，每行一个段落，列包含原文、修改后文本、问题列表、建议、风险等级等；
- Phase 8 接入后，新增"逻辑审查与风险校准"工作表，汇总全文级逻辑问题和严格审稿人发现。

### AI_report.html
- **汇总统计看板**，包含：
  - 文档整体统计（总段落数、处理数、跳过数、需修改数）
  - 格式问题分类统计
  - 高风险段落列表
  - 结构逻辑审查结果
  - 严格审稿人意见
  - 风险校准摘要

---

## 9. 现在的 AI 是什么

请明确向听众说明当前阶段的 AI 能力边界：

- **语言审校**：使用 `MockLLMClient`，基于规则匹配触发模拟问题（如检测到"这个东西""完全解决"等口语化/绝对化表达时返回预设结果）。不调用任何外部 API。
- **结构摘要**：使用 `MockLogicLLMClient`，模拟生成段落摘要和章节摘要。
- **全局逻辑审查**：`global_logic_review_engine`，基于大纲和摘要做规则检查（如是否缺摘要、结论是否过强、章节是否断裂等）。
- **严格审稿人**：`strict_critic_agent`，基于规则模拟外审专家挑刺（证据不足、方法不匹配、创新点空洞等）。
- **风险校准**：`risk_calibrator`，对逻辑问题和审稿发现进行置信度加权，避免盲目标 HIGH。
- **真实 LLM 是 Phase 9**：当前系统已预留统一的 LLM 工厂接口，后续接入 OpenAI / Claude / DeepSeek / 通义千问时，只需新增 client 实现，不需改 pipeline 结构。
- **Mock 模式会永久保留**：方便无 API key 环境测试、CI 跑通、快速验证。

---

## 10. 一次演示时我该怎么讲（3-5 分钟口播稿）

> 建议边操作边讲，以下口播稿对应前端页面操作顺序。

---

**【打开首页】**

"大家看，这是 DocProof Agent 的首页。它的定位不是普通的 AI 润色工具，而是一个面向 Word 长篇论文的智能预审系统。核心原则是：原始文件永不修改，所有审校建议都以独立文件输出。"

**【上传 Word】**

"我们先上传一篇毕业论文的 docx 文件。前端只负责传文件，不做任何解析——所有文档处理都在后端。"

**【配置审校】**

"上传成功后，进入配置页。目前支持三种审校模式：
- `combined` 综合审校，会走完整流程包括结构逻辑审查；
- `format_only` 只检查格式；
- `language_only` 只做语言审校。

还有三档力度：温和、标准、严格。这里我们选综合审校 + 标准力度，点击开始。"

**【任务进入队列】**

"前端立刻拿到 task_id，跳转到进度页。这里每 3 秒自动轮询后端状态。任务先进入 `queued`，然后由 Celery worker 异步消费。"

**【Worker 异步处理】**

"在后端，worker 会执行统一的 `run_review_pipeline`。我给大家快速过一下它做了什么：

1. **解析文档**：用 python-docx + lxml 把 Word 拆成自然段，提取文字、样式、XML、格式信息；
2. **段落分类**：识别正文、标题、公式段、图题、表题、参考文献、空段；
3. **公式保护**：检测到 oMath 或 m:oMath 的段落自动标记为 formula，跳过语言审校，防止破坏公式；
4. **格式检查**：对照 academic_cn 模板，检查字体、字号、缩进、行距等；
5. **语言审校**：对正文段落逐段做学术语言检查，目前由 mock LLM 完成；
6. **结构逻辑审查（Phase 8）**：构建大纲、生成摘要、检查全文逻辑链条、模拟严格审稿人挑刺、做风险校准；
7. **生成三个输出文件**：docx 附录、Excel 对照表、HTML 报告。"

**【展示结果】**

"任务完成后自动跳转到结果页。我们下载三个文件来看：

- **Word 文件**：打开后原文完全没变，拉到最底下能看到 AI 审校建议附录，还有结构逻辑与深度审查板块；
- **Excel 表**：逐段对照，每段的问题、建议、风险等级一目了然，方便作者逐项修改；
- **HTML 报告**：汇总视图，适合导师或审稿人快速扫一眼整体质量。"

---

## 11. 演示时的技术亮点

1. **原始文件永不修改**：所有输出都是新文件，用户原文零风险。
2. **公式段自动保护**：通过 XML 检测 oMath 标签，公式段默认跳过，不会被 LLM 误改。
3. **统一 Pipeline 入口**：`run_review_pipeline` 是 CLI、API、Worker 的唯一入口，同一套逻辑三套场景复用。
4. **Celery 异步任务**：大文档审校耗时较长，做成异步任务后前端秒级响应，用户不用等待。
5. **PostgreSQL 持久化**：任务状态、段落、审校结果全部落库，服务重启不丢数据。
6. **输出文件路径安全校验**：下载接口用 `Path.resolve()` + `relative_to()` 做边界检查，防止路径穿越攻击。
7. **Phase 8 结构逻辑审查**：不只是改句子，还能检查章节断裂、结论过强、证据不足等全文级问题。
8. **Mock-first 架构**：无 API key 也能完整跑通全部流程，测试和演示都不依赖外部服务。
9. **规则引擎 + LLM 分层**：格式检查用规则，语言审校用 LLM，结构逻辑用规则 + 摘要，各层职责清晰。
10. **真实 LLM 预留接口**：工厂模式设计，Phase 9 接入 OpenAI / Claude 时只需新增 client，不改 pipeline。

---

## 12. 当前限制和后续路线

诚实说明当前边界，避免过度承诺：

- **未接真实 LLM**：当前语言审校是 mock 模式，返回的是基于规则触发的模拟结果，不是真实大模型生成；
- **strict_reviewer 未作为独立模式开放**：枚举已预留，但单独选择该模式会报 `NotImplementedError`；
- **没有用户登录 / 权限系统**：任何人都能上传和下载，适合单机演示和内部使用；
- **没有 Alembic 数据库迁移**：目前靠 `Base.metadata.create_all()` 建表，生产环境需要引入 Alembic；
- **没有生产部署脚本**：当前是开发环境直接启动，后续需要 Docker 编排、日志、监控；
- **不做 Word 批注 / Track Changes**：MVP 采用附录模式，P2/P3 才考虑内联批注和修订模式；
- **不做 PDF / .doc 输入**：目前只支持 `.docx`。

**后续路线**：

| 阶段 | 目标 |
|------|------|
| Phase 9 | 接入真实 LLM（OpenAI / Claude / DeepSeek 等），保留 mock  fallback |
| Phase 10 | 引入 Alembic 数据库迁移 |
| Phase 11 | 用户系统、任务历史、文件权限、生产部署 |

---

## 需要确认的地方

1. **CLAUDE.md 与代码的一致性**：CLAUDE.md 第 7 节 Pipeline 文档中 MVP 固定流程只列到第 10 步（生成 html_report），Phase 8 标注为"后续追加"。但实际上 `pipeline.py` 已经完整接入了 Phase 8（build_outline / build_summaries / global_logic_review / strict_critic / calibrate_risks）。代码层面 Phase 8D 已完成，建议后续更新 PIPELINE.md 和 CLAUDE.md 中的阶段描述，避免文档滞后于实现。

2. **TaskStatus 初始状态**：`tasks.py` 中创建任务时显式设置 `status=TaskStatus.QUEUED.value`，但 `models.py` 中 `ReviewTask.status` 的默认值仍是 `"created"`。两者逻辑上不冲突（代码显式覆盖了默认值），但数据库默认值可以后续清理为 `"queued"` 以保持一致。

3. **`datetime.utcnow()` 弃用警告**：代码中多处使用 `datetime.utcnow()`，Python 3.12+ 会报 DeprecationWarning。当前不影响功能，但后续建议迁移到 `datetime.now(timezone.utc)`。

---

*本文档基于代码当前状态（截至 Phase 8D 完成）撰写，供演示参考。*
