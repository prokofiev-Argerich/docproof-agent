# DocProof Agent — Pipeline 文档

## 统一入口

```python
def run_review_pipeline(
    task_id: str,
    file_path: str,
    original_filename: str,
    config: ReviewConfig
) -> ReviewPipelineResult:
```

CLI、API、Worker 共用此入口。

## MVP 固定流程（10 步）

1. `parse_docx` — 解析 docx，提取段落、runs、格式、raw_xml
2. `classify_paragraphs` — 识别段落类型
3. `decide_should_process` — 设置 should_process 和 skip_reason
4. `run_format_checks` — 基于模板检查格式
5. `run_language_review` — 对 should_process=true 的段落做语言审校
6. `validate_results` — 校验结果完整性
7. `generate_review_docx` — 附录模式生成 review docx
8. `generate_review_table_xlsx` — 生成 Excel 对照表
9. `generate_html_report` — 生成 HTML 报告
10. return — 返回 ReviewPipelineResult

## 后续追加（MVP 后）

11. `build_outline`
12. `summarize_sections`
13. `global_logic_review`
14. `strict_critic_review`
15. `risk_calibration`

只能追加，不能破坏前 10 步。
