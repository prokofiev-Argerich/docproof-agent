# CLAUDE.md

你正在开发一个名为 **DocProof Agent** 的项目。

这是一个面向 Word 长篇论文 / 报告的智能预审系统，不是普通润色工具。

本文件是项目的最高优先级工程约束。

每次修改代码前，必须先阅读本文件。

不要擅自改变本文件定义的目录结构、数据结构、枚举、Pipeline、输出策略和阶段边界。

---

# 1. 产品定位

DocProof Agent 是一个面向 `.docx` 长篇文档的智能预审系统。

核心能力：

1. 上传 `.docx` 文件；
2. 解析 Word 文档结构；
3. 按自然段切分；
4. 识别段落类型；
5. 保护公式段，默认跳过；
6. 用规则引擎检查硬格式；
7. 用 LLM 或 mock LLM 审校学术语言；
8. 后续支持局部逻辑、全文结构逻辑和严格审稿人模式；
9. 生成新的审阅文件；
10. 原始文件永不修改。

第一阶段目标是稳定 MVP。

第一阶段不做：

- Word 插件；
- 真实分页；
- Track Changes；
- 复杂公式数学验证；
- 登录系统。

---

# 2. 项目总原则

必须遵守以下原则：

1. 原始 `.docx` 永不修改。
2. 所有输出文件必须另存到 `storage/outputs/{task_id}/`。
3. 公式段默认跳过，不送入普通语言审校。
4. LLM 必须支持 mock 模式。
5. CLI、API、Worker 必须共用同一套 pipeline，不允许各写一套逻辑。
6. 业务逻辑必须放在 `services/`，不能写在 route 里。
7. 数据结构以 `schemas/` 中的 Pydantic model 为准。
8. 枚举值必须统一定义在 `backend/app/core/enums.py`，不允许在各模块随意写字符串。
9. 所有阶段输出必须可被后续阶段复用。
10. MVP 优先稳定，不追求复杂 Word 内联批注。
11. 不要擅自重构已有代码。
12. 不要擅自改变技术栈。
13. 不要实现当前阶段范围之外的功能。

---

# 中文字符串与引号规则

本项目包含大量中文提示语、审校建议、错误原因、Prompt 文本和 HTML 报告文本。为了避免 Python 字符串语法错误，必须遵守以下规则。

## 基本规则

1. Python 源文件必须保存为 UTF-8。
2. 中文提示语、`reason`、`suggestion`、Prompt、HTML 报告文本中，如果需要表示引用内容，优先使用中文引号 `“ ”`。
3. 不要在双引号字符串中直接嵌套未转义的英文双引号 `"`。
4. 如果必须使用英文双引号，请使用单引号包裹外层字符串，或对内部双引号进行转义。
5. 每轮完成后必须对本轮修改的 Python 文件运行 `py_compile`。

## 禁止写法

以下示例是**错误写法**，用于说明不要这样写：

```python
suggestion = "建议使用"显著"时提供数据支撑。"
```

```python
reason = "图题格式不规范，建议以"图 X"或"Figure X"开头。"
```

这些写法会导致 Python 字符串提前闭合，并触发：

```text
SyntaxError: invalid syntax. Perhaps you forgot a comma?
```

---

# 3. 固定技术栈

不要自行更换技术栈。

## 后端

- Python 3.11+
- FastAPI
- Pydantic
- SQLAlchemy
- Celery
- Redis
- PostgreSQL

## 文档处理

- python-docx
- lxml
- openpyxl

## 前端

- Next.js
- TypeScript
- Tailwind CSS

## 文件存储

- 本地 `storage/uploads`
- 本地 `storage/outputs`

## LLM

第一阶段优先实现：

- `mock_client`

后续再通过统一接口接入：

- OpenAI
- Claude
- DeepSeek
- 通义千问
- 本地模型

---

# 4. 固定目录结构

必须按以下结构创建和维护，不要自行改名。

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

  storage/
    uploads/
    outputs/

  backend/
    app/
      main.py

      core/
        config.py
        logging.py
        enums.py

      api/
        routes/
          health.py
          files.py
          tasks.py
          downloads.py

      db/
        session.py
        base.py
        models.py

      schemas/
        document.py
        paragraph.py
        format.py
        review.py
        task.py
        output.py

      services/
        pipeline.py
        document_parser.py
        paragraph_classifier.py
        format_rule_engine.py
        prompt_builder.py
        language_review_engine.py
        result_validator.py

        llm/
          base.py
          mock_client.py
          openai_client.py
          factory.py

        output/
          review_docx_generator.py
          review_table_generator.py
          html_report_generator.py

      workers/
        celery_app.py
        tasks.py

      utils/
        inspect_docx.py
        check_format.py
        review_language.py
        generate_review.py

      config/
        style_templates/
          academic_cn.json

    tests/
      test_health.py
      test_paragraph_classifier.py
      test_format_rule_engine.py
      test_mock_language_review.py

    requirements.txt
    Dockerfile

  frontend/
    app/
      page.tsx
      tasks/
        [taskId]/
          page.tsx
          result/
            page.tsx

    components/
      FileUpload.tsx
      ReviewConfigForm.tsx
      TaskProgress.tsx
      ResultTabs.tsx
      DownloadPanel.tsx

    lib/
      api.ts

    types/
      api.ts

    package.json
    Dockerfile
```

---

# 5. 固定枚举

统一定义在：

```text
backend/app/core/enums.py
```

不要在其他模块重复写字符串。

```python
from enum import Enum


class ParagraphType(str, Enum):
    BODY = "body"
    HEADING = "heading"
    FORMULA = "formula"
    FIGURE_CAPTION = "figure_caption"
    TABLE_CAPTION = "table_caption"
    REFERENCE = "reference"
    CODE = "code"
    FOOTNOTE = "footnote"
    EMPTY = "empty"
    UNKNOWN = "unknown"


class ReviewMode(str, Enum):
    FORMAT_ONLY = "format_only"
    LANGUAGE_ONLY = "language_only"
    COMBINED = "combined"
    STRICT_REVIEWER = "strict_reviewer"


class ReviewStrength(str, Enum):
    MILD = "mild"
    STANDARD = "standard"
    STRICT = "strict"


class FormulaMode(str, Enum):
    SKIP = "skip"
    TEXT_ONLY = "text_only"


class TaskStatus(str, Enum):
    CREATED = "created"
    QUEUED = "queued"
    PARSING = "parsing"
    CLASSIFYING = "classifying"
    CHECKING_FORMAT = "checking_format"
    REVIEWING_LANGUAGE = "reviewing_language"
    GENERATING_OUTPUTS = "generating_outputs"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    PARTIAL_COMPLETED = "partial_completed"


class RiskLevel(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"
    SKIP = "skip"
```

说明：

- `STRICT_REVIEWER` 先作为枚举保留。
- MVP 阶段可以不完整实现严格审稿人模式。
- API 和数据库需要能接受该值。
- 未实现时应明确返回 `501 Not Implemented` 或标记为 TODO，不要假装已支持。

---

# 6. 固定数据契约

所有模块必须使用以下 Pydantic 数据结构。

不要在 service 内部私自定义另一套结构。

---

## 6.1 ParsedParagraph

所有文档解析阶段统一输出这个结构。

```python
from pydantic import BaseModel, Field
from app.core.enums import ParagraphType


class RunInfo(BaseModel):
    text: str
    font_name: str | None = None
    font_size_pt: float | None = None
    bold: bool | None = None
    italic: bool | None = None


class ParagraphFormatInfo(BaseModel):
    alignment: str | None = None
    first_line_indent_pt: float | None = None
    left_indent_pt: float | None = None
    right_indent_pt: float | None = None
    line_spacing: float | None = None
    space_before_pt: float | None = None
    space_after_pt: float | None = None


class ParsedParagraph(BaseModel):
    uid: str
    index: int
    text: str
    style_name: str | None = None
    paragraph_type: ParagraphType = ParagraphType.UNKNOWN

    raw_xml: str

    has_formula: bool = False
    has_image: bool = False
    has_table: bool = False

    should_process: bool = False
    skip_reason: str | None = None

    chapter_title: str | None = None
    section_title: str | None = None

    runs: list[RunInfo] = Field(default_factory=list)
    paragraph_format: ParagraphFormatInfo | None = None
```

---

## 6.2 FormatIssue

```python
from pydantic import BaseModel
from app.core.enums import RiskLevel


class FormatIssue(BaseModel):
    paragraph_uid: str | None = None
    issue_type: str = "format"
    issue_name: str
    actual_value: str | None = None
    expected_value: str | None = None
    severity: RiskLevel
    suggestion: str
```

---

## 6.3 LanguageReviewInput

```python
from pydantic import BaseModel, Field
from app.core.enums import ParagraphType, ReviewStrength


class LanguageReviewInput(BaseModel):
    paragraph_uid: str
    paragraph_type: ParagraphType

    current_text: str
    previous_text: str | None = None
    next_text: str | None = None

    glossary: list[str] = Field(default_factory=list)
    protected_terms: list[str] = Field(default_factory=list)

    review_strength: ReviewStrength = ReviewStrength.STANDARD
```

---

## 6.4 LanguageIssue

```python
from pydantic import BaseModel
from app.core.enums import RiskLevel


class LanguageIssue(BaseModel):
    issue_type: str
    original_phrase: str | None = None
    suggested_phrase: str | None = None
    reason: str
    severity: RiskLevel
```

允许的 `issue_type`：

```text
colloquial_expression
non_academic_tone
wordiness
ambiguous_reference
overstatement
weak_logic_connection
term_inconsistency
citation_expression_issue
figure_table_reference_issue
formula_reference_issue
punctuation_issue
unit_format_issue
```

---

## 6.5 LanguageReviewResult

```python
from pydantic import BaseModel, Field
from app.core.enums import RiskLevel


class StyleScore(BaseModel):
    academic_tone: int | None = None
    conciseness: int | None = None
    clarity: int | None = None
    logical_coherence: int | None = None


class LanguageReviewResult(BaseModel):
    paragraph_uid: str
    status: str
    need_revision: bool = False

    original_text: str
    revised_text: str | None = None

    language_issues: list[LanguageIssue] = Field(default_factory=list)
    suggestions: list[str] = Field(default_factory=list)
    reasons: list[str] = Field(default_factory=list)

    style_score: StyleScore | None = None
    risk_level: RiskLevel = RiskLevel.LOW

    error_message: str | None = None
```

---

## 6.6 ReviewConfig

```python
from pydantic import BaseModel, Field
from app.core.enums import ReviewMode, ReviewStrength, FormulaMode


class ReviewConfig(BaseModel):
    review_mode: ReviewMode = ReviewMode.COMBINED
    review_strength: ReviewStrength = ReviewStrength.STANDARD
    split_mode: str = "paragraph"
    formula_mode: FormulaMode = FormulaMode.SKIP
    output_mode: str = "appendix"
    style_template_id: str = "academic_cn"
    glossary: list[str] = Field(default_factory=list)
```

MVP 只支持：

```text
split_mode = paragraph
formula_mode = skip
output_mode = appendix
```

其他值可以保留，但应返回 `501 Not Implemented`，不要假装支持。

---

## 6.7 ReviewPipelineResult

整个 pipeline 最终返回这个结构。

输出文件生成模块只吃这个结构。

```python
from pydantic import BaseModel, Field


class ReviewPipelineResult(BaseModel):
    task_id: str
    original_filename: str
    original_file_path: str

    paragraphs: list[ParsedParagraph] = Field(default_factory=list)
    format_issues: list[FormatIssue] = Field(default_factory=list)
    language_results: list[LanguageReviewResult] = Field(default_factory=list)

    output_dir: str

    stats: dict
```

---

# 7. 固定 Pipeline

所有入口必须调用同一个 pipeline。

不要让 CLI、API、Worker 各自写一套流程。

固定入口：

```python
def run_review_pipeline(
    task_id: str,
    file_path: str,
    original_filename: str,
    config: ReviewConfig
) -> ReviewPipelineResult:
    ...
```

固定流程：

1. `parse_docx`
2. `classify_paragraphs`
3. `decide_should_process`
4. `run_format_checks`
5. `run_language_review`
6. `validate_results`
7. `generate_review_docx`
8. `generate_review_table_xlsx`
9. `generate_html_report`
10. return output file paths and stats

MVP 阶段不要加入结构逻辑审查。

结构逻辑审查后续作为以下阶段追加：

11. `build_outline`
12. `summarize_sections`
13. `global_logic_review`
14. `strict_critic_review`
15. `risk_calibration`

注意：

- 只能追加阶段；
- 不要破坏前 10 步；
- 不要改变 `ReviewPipelineResult` 的已有字段；
- 如需扩展，新增可选字段。

---

# 8. 段落处理规则

必须严格按以下逻辑设置 `should_process`。

```text
paragraph_type = body:
  should_process = true

paragraph_type = heading:
  MVP 阶段 should_process = false
  后续可单独做标题审校

paragraph_type = formula:
  should_process = false
  skip_reason = "contains_formula"

paragraph_type = reference:
  should_process = false
  skip_reason = "reference"

paragraph_type = code:
  should_process = false
  skip_reason = "code_or_symbol_dense"

paragraph_type = empty:
  should_process = false
  skip_reason = "empty"

paragraph_type = figure_caption:
  MVP 阶段 should_process = false
  P1 再做题注审校

paragraph_type = table_caption:
  MVP 阶段 should_process = false
  P1 再做题注审校
```

MVP 只审校普通正文 `body`。

不要一开始处理所有段落类型。

---

# 9. 公式检测规则

公式检测至少包含两层。

---

## 9.1 XML 检测

如果 raw XML 中包含以下任一字符串：

```text
oMath
oMathPara
m:oMath
m:oMathPara
```

则必须设置：

```python
has_formula = True
paragraph_type = ParagraphType.FORMULA
should_process = False
skip_reason = "contains_formula"
```

---

## 9.2 符号密度辅助判断

如果文本很短但包含大量数学符号，可以辅助判断为公式段或符号密集段。

数学符号包括但不限于：

```text
=
∑
∫
√
α
β
γ
δ
λ
μ
σ
≤
≥
≈
→
```

优先级：

1. XML 公式检测最高；
2. 样式和文本规则次之；
3. 符号密度只作为辅助，不要过度误判普通正文。

---

# 10. 输出文件策略

这里非常重要。

MVP 不做真正的 Word 批注。

MVP 不做 Track Changes。

MVP 不尝试复杂的段后 XML 插入。

MVP 不在原段落旁边插入审校块。

---

## 10.1 MVP 输出方式：附录模式

MVP 采用最稳定的方式：

1. 复制原始 docx 为 `AI_review.docx`；
2. 在文档末尾追加一个“AI 审校建议附录”；
3. 附录中按 `paragraph_uid` 列出建议；
4. Excel 对照表负责逐段精确对照；
5. HTML 报告负责汇总。

这样可以最大程度避免破坏 Word 原格式。

---

## 10.2 AI_review.docx 结构

```text
原文完整保留

……

附录：AI 审校建议

P000001
原文：……
修改后：……
问题：……
理由：……
风险等级：……

P000002
……
```

---

## 10.3 后续版本输出策略

P1 再做：

```text
在对应段落后插入建议块
```

P2 再做：

```text
Word comments 批注
```

P3 再做：

```text
Track Changes 修订模式
```

MVP 不要实现这些。

---

# 11. 固定输出文件命名

所有结果保存到：

```text
storage/outputs/{task_id}/
```

文件命名：

```text
{safe_original_name}_AI_review.docx
{safe_original_name}_AI_review_table.xlsx
{safe_original_name}_AI_report.html
```

其中：

```text
safe_original_name = 去掉扩展名，并替换非法文件名字符
```

---

# 12. LLM Mock 规则

MVP 必须优先保证 mock 模式跑通。

环境变量：

```text
LLM_MOCK_MODE=true
```

`mock_client` 不调用任何外部 API。

---

## 12.1 Mock 命中规则

对于包含以下词语的段落：

```text
这个东西
搞清楚
非常好
完全解决
显著提升
很多很多
```

mock 应返回模拟问题。

---

## 12.2 Mock 返回示例

```json
{
  "paragraph_uid": "P000001",
  "status": "success",
  "need_revision": true,
  "original_text": "这个东西能够完全解决该问题。",
  "revised_text": "该方法能够在一定程度上缓解该问题。",
  "language_issues": [
    {
      "issue_type": "colloquial_expression",
      "original_phrase": "这个东西",
      "suggested_phrase": "该方法",
      "reason": "原表达口语化且指代不明。",
      "severity": "medium"
    },
    {
      "issue_type": "overstatement",
      "original_phrase": "完全解决",
      "suggested_phrase": "在一定程度上缓解",
      "reason": "原表达过于绝对，缺少证据支撑。",
      "severity": "high"
    }
  ],
  "suggestions": [
    "建议避免口语化表达。",
    "建议弱化绝对化结论。"
  ],
  "reasons": [
    "修改后更符合学术论文表达。",
    "修改后降低了结论过强的风险。"
  ],
  "style_score": {
    "academic_tone": 2,
    "conciseness": 3,
    "clarity": 3,
    "logical_coherence": 3
  },
  "risk_level": "high"
}
```

---

## 12.3 无明显问题时的 Mock 返回

```json
{
  "status": "success",
  "need_revision": false,
  "revised_text": null,
  "language_issues": [],
  "suggestions": [],
  "reasons": [],
  "risk_level": "low"
}
```

---

# 13. Prompt 规则

真实 LLM 后续实现时必须遵守以下原则。

---

## 13.1 学术语言审校 Prompt 核心要求

LLM 的任务是审校“当前段落”的语言是否符合毕业论文写作要求。

可以参考上下文，但只能修改当前段落。

必须重点检查：

1. 是否存在口语化、网络化、宣传化表达；
2. 是否存在不够学术、不够客观的表达；
3. 是否存在冗余、重复、啰嗦的表达；
4. 是否存在指代不明、逻辑衔接不清的问题；
5. 是否存在过度绝对化、夸大化、缺乏证据支撑的判断；
6. 是否存在术语不一致；
7. 是否存在图表、公式、文献引用表达不规范；
8. 是否存在标点、单位、数字格式问题。

必须遵守：

1. 保持原意不变；
2. 不新增事实、数据、结论；
3. 不修改公式、变量名、编号、引用编号、图表编号；
4. 不改变专业术语，除非术语表要求统一；
5. 如果原文已经符合学术表达，返回 `need_revision=false`；
6. 对高风险修改必须说明原因；
7. 输出必须是严格 JSON。

---

# 14. API 固定契约

---

## 14.1 上传文件

```http
POST /api/files/upload
```

返回：

```json
{
  "document_id": "uuid",
  "filename": "paper.docx",
  "file_size": 1234567
}
```

---

## 14.2 创建任务

```http
POST /api/tasks
```

请求：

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

MVP 只支持：

```text
split_mode = paragraph
formula_mode = skip
output_mode = appendix
```

其他值可以保留枚举，但应返回：

```text
501 Not Implemented
```

不要假装已经支持。

---

## 14.3 查询任务状态

```http
GET /api/tasks/{task_id}
```

返回：

```json
{
  "task_id": "uuid",
  "status": "reviewing_language",
  "total_paragraphs": 1200,
  "processed_paragraphs": 350,
  "skipped_paragraphs": 80,
  "failed_paragraphs": 2,
  "progress": 0.29
}
```

---

## 14.4 查询结果问题

```http
GET /api/tasks/{task_id}/issues
```

MVP 返回统一列表即可，不要做复杂筛选。

---

## 14.5 查询下载文件

```http
GET /api/tasks/{task_id}/downloads
```

返回：

```json
{
  "files": [
    {
      "type": "review_docx",
      "filename": "paper_AI_review.docx",
      "download_url": "/api/files/download/{file_id}"
    },
    {
      "type": "review_table",
      "filename": "paper_AI_review_table.xlsx",
      "download_url": "/api/files/download/{file_id}"
    },
    {
      "type": "report",
      "filename": "paper_AI_report.html",
      "download_url": "/api/files/download/{file_id}"
    }
  ]
}
```

---

# 15. 数据库模型

第 1 轮就创建 SQLAlchemy model 文件。

可以先不全部使用，但表结构要提前固定，避免后续重构。

必须包含：

1. `documents`
2. `review_tasks`
3. `paragraphs`
4. `review_results`
5. `format_issues`
6. `output_files`

---

## 15.1 documents

字段：

```text
id
user_id nullable
original_filename
file_path
file_size
paragraph_count
word_count
has_formula
has_table
has_image
created_at
deleted_at
```

---

## 15.2 review_tasks

字段：

```text
id
document_id
status
review_mode
review_strength
split_mode
formula_mode
output_mode
style_template_id
total_paragraphs
processed_paragraphs
skipped_paragraphs
failed_paragraphs
started_at
finished_at
error_message
created_at
```

---

## 15.3 paragraphs

字段：

```text
id
task_id
paragraph_index
paragraph_uid
section_title
chapter_title
paragraph_type
text
style_name
has_formula
has_table
has_image
should_process
skip_reason
created_at
```

---

## 15.4 review_results

字段：

```text
id
task_id
paragraph_id
status
need_revision
revised_text
language_issues JSON
local_logic_issues JSON nullable
suggestions JSON
reasons JSON
risk_level
llm_model
prompt_tokens
completion_tokens
error_message
created_at
```

---

## 15.5 format_issues

字段：

```text
id
task_id
paragraph_id nullable
issue_type
issue_name
actual_value
expected_value
severity
suggestion
created_at
```

---

## 15.6 output_files

字段：

```text
id
task_id
file_type
filename
file_path
created_at
```

---

# 16. 阶段开发计划

必须按阶段实现。

不要跨阶段做功能。

---

## 第 0 轮：只写计划，不写代码

输出：

1. 理解的产品目标；
2. MVP 范围；
3. 明确不做的功能；
4. 目录结构；
5. 核心数据结构；
6. pipeline 顺序；
7. 输出文件策略；
8. 每一阶段实现顺序；
9. 仍有歧义的地方。

禁止写代码。

---

## 第 1 轮：创建骨架 + 契约文件

只做：

```text
项目目录
CLAUDE.md
README.md
docs
FastAPI health
SQLAlchemy models 文件
Pydantic schemas 文件
枚举文件
docker-compose
.env.example
```

禁止：

```text
不要实现 docx 解析
不要实现 LLM
不要实现前端复杂页面
```

---

## 第 2 轮：docx 解析 + 分类

只做：

```text
document_parser.py
paragraph_classifier.py
inspect_docx.py
相关测试
```

禁止：

```text
不要接数据库
不要接 API
不要生成输出文件
不要接 LLM
```

---

## 第 3 轮：格式检查

只做：

```text
format_rule_engine.py
academic_cn.json
check_format.py
测试
```

禁止：

```text
不要让 LLM 检查字体字号
不要改 docx
```

---

## 第 4 轮：语言审校 mock

只做：

```text
llm base
mock client
prompt builder
language_review_engine
result_validator
review_language.py
测试
```

禁止：

```text
不要接真实 API 作为必要条件
不要处理公式段
不要处理 reference/code
```

---

## 第 5 轮：统一 pipeline + 输出文件

只做：

```text
pipeline.py
review_docx_generator.py
review_table_generator.py
html_report_generator.py
generate_review.py
```

输出：

```text
review.docx 使用附录模式
review.xlsx
report.html
```

禁止：

```text
不要实现 Word comments
不要实现 Track Changes
不要段后插入
```

---

## 第 6 轮：API + DB + Celery

只做：

```text
文件上传
任务创建
worker 调用 pipeline
任务状态
下载文件
```

禁止：

```text
不要新增业务流程
不要改变 pipeline contract
```

---

## 第 7 轮：前端 MVP

只做：

```text
上传页
任务进度页
结果下载页
```

禁止：

```text
不要做登录
不要做复杂审稿意见 UI
不要做 Word 插件
```

---

## 第 8 轮：结构逻辑与严格审稿人

这轮在 MVP 稳定后再做。

新增：

```text
outline_builder
summarizer
global_logic_review_engine
strict_critic_agent
risk_calibrator
```

禁止：

```text
不要破坏原 pipeline
只能追加阶段
```

---

# 17. 当前阶段明确不做

当前阶段不要做以下功能：

1. 不做 Word 插件。
2. 不做 Track Changes。
3. 不做 Word comments。
4. 不做真实分页。
5. 不做 PDF 输入。
6. 不做 `.doc` 输入。
7. 不做用户登录。
8. 不做多人协作。
9. 不做权限系统。
10. 不做复杂公式数学正确性验证。
11. 不做视觉版式检查。
12. 不做生产级安全系统。
13. 不做私有化部署脚本。
14. 不做未要求的重构。
15. 不改变已经定义的数据契约。

---

# 18. 严格审稿人模式说明

严格审稿人模式是后续功能，不属于 MVP 必须完成内容。

但架构上要预留。

其目标是：

> 不是润色，而是像论文外审专家一样挑刺。

重点发现：

1. 研究问题不清；
2. 证据不足；
3. 结论过强；
4. 创新点支撑不足；
5. 方法与目标不对应；
6. 实验无法支撑结论；
7. 章节标题与内容不匹配；
8. 摘要、正文、结论不一致；
9. 文献综述只是罗列；
10. 逻辑链条断裂。

严格审稿人模式必须遵守：

1. 不默认原文正确；
2. 不输出泛泛表扬；
3. 不为了礼貌弱化问题；
4. 如果证据不足，必须明确指出“证据不足”；
5. 如果结论过强，必须指出“结论过强”；
6. 如果实验不能支撑结论，必须标记 high 或 critical。

MVP 阶段只保留枚举和接口，不强制实现完整审稿逻辑。

---

# 19. 验收标准

## MVP 必须满足

1. 用户可以上传 `.docx`；
2. 后端能保存文件；
3. 系统能解析段落；
4. 系统能识别普通正文、标题、公式段、图题、表题、参考文献、空段；
5. 含公式段默认跳过；
6. 系统能根据 `academic_cn` 模板检查基础格式；
7. 系统能在 mock LLM 模式下完成语言审校；
8. 系统能生成：
   - `{safe_original_name}_AI_review.docx`
   - `{safe_original_name}_AI_review_table.xlsx`
   - `{safe_original_name}_AI_report.html`
9. 用户可以通过前端下载这些文件；
10. 原始 `.docx` 不被修改；
11. README 中有完整启动说明；
12. 测试可以运行。

---

# 20. 每次开发完成后必须输出

每一轮完成后，必须说明：

1. 本轮完成了什么；
2. 修改了哪些文件；
3. 如何运行；
4. 如何测试；
5. 哪些功能尚未实现；
6. 是否遵守了 `CLAUDE.md`；
7. 是否改变了任何数据契约。如果改变，必须说明原因，但原则上不允许改变。

---

# 21. 关键提醒

不要把这个项目实现成：

> LLM 直接改 Word

正确架构是：

```text
docx 结构解析
+
规则格式检查
+
LLM 学术语言审校
+
公式保护
+
安全输出审阅文件
+
后续追加结构逻辑审查和严格审稿人模式
```

MVP 的核心是稳定、可运行、可下载结果，而不是一次性实现全部高级能力。
