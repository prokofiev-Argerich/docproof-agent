# DocProof Agent -- Pipeline 文档

## 统一入口

```python
def run_review_pipeline(
    task_id: str,
    file_path: str,
    original_filename: str,
    config: ReviewConfig,
    progress_callback: Callable[..., None] | None = None,
    control_callback: Callable[[], None] | None = None,
) -> ReviewPipelineResult:
```

CLI、API、Worker 共用此入口。

## 完整流程（15 步）

### MVP 核心（10 步）

1. `parse_docx` -- 解析 docx，提取段落、runs、格式、raw_xml
2. `classify_paragraphs` -- 识别 9 种段落类型
3. `decide_should_process` -- 设置 should_process 和 skip_reason
4. `run_format_checks` -- 基于 academic_cn 模板检查格式（format_only / combined）
5. `run_language_review` -- 对 should_process=true 的段落做语言审校（language_only / combined）
   - Mock LLM（默认）或 OpenAI 兼容真实 LLM
   - 公式段、reference、code、empty、heading 均跳过
6. `validate_results` -- 校验结果完整性
7. `generate_review_docx` -- appendix 模式生成 review docx
8. `generate_review_table_xlsx` -- 生成 Excel 对照表
9. `generate_html_report` -- 生成 HTML 报告
10. return -- 返回 ReviewPipelineResult

### 结构逻辑审查（5 步，仅在 `combined` 模式下执行）

11. `build_outline` -- 从 ParsedParagraph 构建标题树
12. `build_summaries` -- 段落/小节/章节/全文四级摘要
    - paragraph 摘要：mock/local（始终）
    - section/chapter/document 摘要：MockLogicLLMClient（默认）或 OpenAICompatibleLogicClient（可选）
    - 结构逻辑层独立开关：`LOGIC_LLM_MOCK_MODE`
    - 失败自动 fallback 到 mock summary，任务不中断
13. `run_global_logic_review` -- 全局结构逻辑审查（rule-based）
    - 检查：缺章节、空内容、结论过强、标题内容不匹配等
14. `run_strict_critic` -- 严格审稿人规则检查（rule-based）
    - 检查：证据不足、方法细节不足、过度宣称、章节逻辑断裂等
15. `calibrate_risks` -- 风险校准
    - 高置信度问题升级，低置信度问题限制
    - 输出校准后的 issues + findings + 统计摘要

## 审校模式分发

| 模式 | 执行阶段 |
|------|----------|
| `format_only` | 1-3 + 4 + 6-10 |
| `language_only` | 1-3 + 5-6 + 7-10 |
| `combined` | 1-15（全部） |
| `strict_reviewer` | 保留占位，抛出 `NotImplementedError` |

## 任务控制

Pipeline 接收两个 callback：

- `control_callback()` -- worker 在阶段边界和每段审校前调用
  - 内部检查数据库任务状态
  - paused 时 sleep 轮询，cancelled 时抛 `TaskCancelled`
  - **cooperative 模式**：当前段落处理完成后响应

- `progress_callback(status, progress, ...)` -- 更新进度到数据库
  - 写 DB 前先调用 `control_callback()`
  - 不会覆盖 paused / cancelled 状态

## 输出文件

所有输出保存到 `storage/outputs/{task_id}/`：

```
{safe_original_name}_AI_review.docx      # 原文 + 审校建议附录
{safe_original_name}_AI_review_table.xlsx  # 逐段对照表
{safe_original_name}_AI_report.html      # 统计 + 结构逻辑 + 风险校准
```

- `combined` 模式下，docx 附录末尾追加"结构逻辑与深度审查"
- `combined` 模式下，xlsx 新增"逻辑审查与风险校准"工作表
- `combined` 模式下，html 包含结构逻辑审查、严格审稿人意见、风险校准摘要
