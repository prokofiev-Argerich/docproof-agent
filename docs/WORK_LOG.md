# DocProof Agent Work Log

## Current Phase
第 1 轮已完成并验收通过。
第 2 轮已完成并验收通过。
第 3 轮尚未开始。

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

## Next Phase
第 3 轮：格式检查。

## Phase 2 Allowed Scope
只允许实现以下文件或测试：

- backend/app/services/document_parser.py
- backend/app/services/paragraph_classifier.py
- backend/app/utils/inspect_docx.py
- backend/tests/test_paragraph_classifier.py

第 2 轮目标：
1. 使用 python-docx + lxml 解析 .docx。
2. 输出 list[ParsedParagraph]。
3. 提取 uid、index、text、style_name、raw_xml。
4. 提取 runs 信息。
5. 提取 paragraph_format。
6. 检测 has_formula、has_image、has_table。
7. 识别 body、heading、formula、figure_caption、table_caption、reference、code、empty、unknown。
8. 公式检测优先使用 raw_xml 中的 oMath / oMathPara / m:oMath / m:oMathPara。
9. 符号密度只作为辅助判断。
10. MVP 只让 body 的 should_process=true。
11. formula、reference、code、empty、heading、figure_caption、table_caption 都不处理，并设置 skip_reason。
12. inspect_docx.py 支持：
    cd backend
    python -m app.utils.inspect_docx ../path/to/file.docx
13. inspect_docx.py 输出：
    - 总段落数
    - 各段落类型数量
    - 前 20 个段落的 uid、type、has_formula、style_name、text preview

## Phase 2 Classification Priority
段落分类优先级：

1. empty：文本为空或仅空白；
2. formula：raw_xml 中包含 oMath / oMathPara / m:oMath / m:oMathPara；
3. heading：style_name 包含 Heading 或 标题；
4. figure_caption：文本以 图、Figure、Fig. 开头；
5. table_caption：文本以 表、Table 开头；
6. reference：位于参考文献章节后，或文本以 [1]、[2] 等编号开头；
7. code：符号密度高或疑似代码/路径/命令；
8. body：普通自然语言正文；
9. unknown：无法判断。

## Phase 2 Forbidden
第 2 轮禁止做以下内容：

- 不接数据库。
- 不接 API。
- 不生成 Word / Excel / HTML 输出文件。
- 不接 LLM。
- 不实现格式检查。
- 不实现 pipeline。
- 不实现 Celery。
- 不实现前端页面。
- 不改变 schemas。
- 不改变 enums。
- 不改变数据契约。
- 不修改 CLAUDE.md。
- 不做当前阶段范围之外的功能。

## Dependency Rule for Phase 2
第 2 轮默认不修改 requirements.txt。
如果发现 python-docx 或 lxml 未在 requirements.txt 中，必须先报告并等待用户确认，不要擅自修改依赖文件。

第 2 轮不得修改 backend/app/schemas/* 和 backend/app/core/enums.py。
只能导入和使用已有 ParsedParagraph、RunInfo、ParagraphFormatInfo、ParagraphType。
如果发现现有 schema 无法满足解析需求，必须停止并询问用户。

## Test Commands
第 2 轮完成后至少运行：

cd backend
pytest tests/ -v

如需要手动检查 docx：

cd backend
python -m app.utils.inspect_docx ../path/to/file.docx

## Next Session Instructions
新会话开始时，必须先阅读：
- CLAUDE.md
- docs/WORK_LOG.md

然后先复述：
1. 当前阶段；
2. 第 1 轮完成状态；
3. 第 2 轮允许修改的文件；
4. 第 2 轮禁止事项；
5. 是否需要改变任何 schema 或 enum。

在用户确认前，不要写代码。
