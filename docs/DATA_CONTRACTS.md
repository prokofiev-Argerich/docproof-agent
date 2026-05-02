# DocProof Agent — 数据契约文档

所有数据结构定义在 `backend/app/schemas/` 中，以 Pydantic model 为准。

详细字段定义见 CLAUDE.md 第 6 节。

## Schema 文件分布

| 文件 | 包含的模型 |
|------|-----------|
| document.py | RunInfo, ParagraphFormatInfo, ParsedParagraph |
| paragraph.py | ParagraphSummary |
| format.py | FormatIssue |
| review.py | LanguageReviewInput, LanguageIssue, StyleScore, LanguageReviewResult |
| task.py | ReviewConfig, TaskCreateRequest, TaskStatusResponse, UploadResponse |
| output.py | ReviewPipelineResult |

## 数据库表

| 表名 | 用途 |
|------|------|
| documents | 上传的文档元信息 |
| review_tasks | 审校任务及状态 |
| paragraphs | 解析后的段落 |
| review_results | 语言审校结果 |
| format_issues | 格式问题 |
| output_files | 生成的输出文件记录 |

详细字段定义见 CLAUDE.md 第 15 节。
