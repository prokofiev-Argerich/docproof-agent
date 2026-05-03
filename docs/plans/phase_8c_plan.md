# Phase 8C 实现计划：严格审稿人 + 风险校准

## 当前状态

- Phase 8A 完成：logic schema、outline_builder、summarizer、mock logic client
- Phase 8B 完成：global_logic_review_engine、LogicIssue、GlobalLogicReviewResult
- 后端全量测试：200 passed
- Phase 8C 只做 standalone strict_critic_agent + risk_calibrator
- 不接 pipeline、不改 output generators、不改 API / Worker / DB / Frontend

## 约束

- 不修改 Phase 8A / 8B 已有模型字段语义
- 不修改 enums.py
- 不修改 pipeline.py
- 不修改 output generators、API、Worker、DB、Frontend
- import 路径统一使用 `from app.xxx import ...`
- Pydantic list 字段使用 `Field(default_factory=list)`

---

## Step 1：扩展 schemas/logic.py — 新增 3 个模型

在文件末尾追加，不修改已有模型：

```python
class StrictCriticFinding(BaseModel):
    finding_type: str                # e.g. "insufficient_evidence", "logic_gap", "overclaim"
    title: str                       # 简短标题
    critique: str                    # 详细批评内容
    evidence: list[str] = Field(default_factory=list)       # 支撑证据片段
    recommendation: str              # 改进建议
    severity: RiskLevel = RiskLevel.MEDIUM
    confidence: float = 0.7          # 0.0-1.0，该发现的置信度
    related_issue_types: list[str] = Field(default_factory=list)  # 关联的 LogicIssue.issue_type
    related_heading_uid: str | None = None
    related_paragraph_uids: list[str] = Field(default_factory=list)


class StrictCriticResult(BaseModel):
    status: str = "success"
    findings: list[StrictCriticFinding] = Field(default_factory=list)
    summary: str = ""


class RiskCalibrationResult(BaseModel):
    status: str = "success"
    calibrated_issues: list[LogicIssue] = Field(default_factory=list)
    calibrated_findings: list[StrictCriticFinding] = Field(default_factory=list)
    high_risk_count: int = 0
    critical_risk_count: int = 0
    summary: str = ""
```

设计说明：
- `StrictCriticFinding` 与 `LogicIssue` 是平行模型，不继承。LogicIssue 是 rule-based engine 的输出，StrictCriticFinding 是 strict critic 的输出。两者字段有差异（critique vs description，confidence 字段，related_issue_types 字段）。
- `confidence` 字段用于 risk_calibrator 做校准决策：低置信度的 finding 不应被升级。
- `RiskCalibrationResult` 同时包含校准后的 issues 和 findings，方便下游统一消费。

---

## Step 2：新增 strict_critic_agent.py

路径：`backend/app/services/strict_critic_agent.py`

### 设计思路

strict_critic_agent 是一个 rule-based 的严格审稿人模拟器。它接收 `DocumentLogicContext` + `GlobalLogicReviewResult`，从"外审专家挑刺"的视角生成 findings。

与 global_logic_review_engine 的区别：
- global_logic_review_engine 检查**结构完整性**（缺章节、空内容等）
- strict_critic_agent 检查**论证质量**（证据不足、逻辑跳跃、结论过强、方法描述不充分等）

### 公开接口

```python
def run_strict_critic(
    context: DocumentLogicContext,
    logic_review: GlobalLogicReviewResult,
) -> StrictCriticResult:
```

### 规则清单（6 条规则）

**Rule 1: `conclusion_without_evidence`**
- 触发条件：结论章节存在，但缺少实验/结果章节（从 logic_review.issues 中检测 `missing_evidence_section`）
- severity: HIGH
- confidence: 0.9
- 批评：结论缺乏实验数据支撑

**Rule 2: `method_without_detail`**
- 触发条件：方法章节存在但其 chapter_summary 过短（< 20 字）或包含"无可审校正文段落"
- severity: MEDIUM
- confidence: 0.7
- 批评：方法描述不够详细，无法复现

**Rule 3: `overclaim_in_abstract`**
- 触发条件：document_summary 中包含过强表述短语（复用 8B 的 _OVERSTRONG_PHRASES 思路，但检查范围更广，增加"首次"、"创新性"、"突破性"等）
- severity: HIGH
- confidence: 0.8
- 批评：摘要/全文摘要中存在过度宣称

**Rule 4: `logic_gap_between_chapters`**
- 触发条件：相邻章节的 key_claims 无交集（如果 key_claims 非空），说明章节间逻辑衔接可能断裂
- severity: MEDIUM
- confidence: 0.5（因为 mock client 的 key_claims 通常为空，所以只在有数据时触发）
- 批评：章节间逻辑衔接不足

**Rule 5: `unsupported_claim_in_chapter`**
- 触发条件：某章节 summary 中包含过强表述，但该章节下的 section 数量为 0 或 paragraph_count 很少（< 2）
- severity: HIGH
- confidence: 0.7
- 批评：章节中存在未充分论证的强断言

**Rule 6: `amplify_existing_high_risk`**
- 触发条件：logic_review 中存在 HIGH 或 CRITICAL 级别的 issue
- severity: 与原 issue 相同
- confidence: 0.9
- 批评：将 global_logic_review 中的高风险问题转化为审稿人视角的批评意见
- 关联：related_issue_types 记录原 issue_type

### 内部结构

```
_OVERCLAIM_PHRASES = ("完全解决", "显著提升", "彻底解决", "证明了", "最优", "首次", "创新性", "突破性")

def _check_conclusion_without_evidence(ctx, review) -> list[StrictCriticFinding]
def _check_method_without_detail(ctx) -> list[StrictCriticFinding]
def _check_overclaim_in_abstract(ctx) -> list[StrictCriticFinding]
def _check_logic_gap_between_chapters(ctx) -> list[StrictCriticFinding]
def _check_unsupported_claim_in_chapter(ctx) -> list[StrictCriticFinding]
def _check_amplify_existing_high_risk(review) -> list[StrictCriticFinding]
def _build_critic_summary(findings) -> str
def run_strict_critic(context, logic_review) -> StrictCriticResult
```

---

## Step 3：新增 risk_calibrator.py

路径：`backend/app/services/risk_calibrator.py`

### 设计思路

risk_calibrator 接收 LogicIssue 列表 + StrictCriticFinding 列表，进行风险校准：
- 高置信度 + 多来源佐证 → 升级 severity
- 低置信度 → 不升级，可能降级
- 避免低风险问题被过度放大
- 输出校准后的完整列表 + 统计摘要

### 公开接口

```python
def calibrate_risks(
    issues: list[LogicIssue],
    findings: list[StrictCriticFinding],
) -> RiskCalibrationResult:
```

### 校准规则

**Issue 校准（LogicIssue → calibrated_issues）：**

1. `corroboration_upgrade`：如果某个 issue 的 issue_type 出现在某个 finding 的 related_issue_types 中，且 finding.confidence >= 0.8，则将 issue severity 升一级（LOW→MEDIUM, MEDIUM→HIGH）。不超过 CRITICAL。
2. `standalone_cap`：如果 issue 没有被任何 finding 佐证，且当前 severity 为 HIGH，降级为 MEDIUM（避免孤立的 rule-based 高风险被过度放大）。
3. `pass_through`：其余 issue 保持原 severity 不变。

**Finding 校准（StrictCriticFinding → calibrated_findings）：**

1. `low_confidence_cap`：confidence < 0.5 的 finding，severity 上限为 MEDIUM（不允许低置信度 finding 为 HIGH/CRITICAL）。
2. `high_confidence_boost`：confidence >= 0.9 且 severity 为 MEDIUM 的 finding，升级为 HIGH。
3. `pass_through`：其余 finding 保持原 severity 不变。

**统计 + 摘要：**
- 统计校准后 high_risk_count 和 critical_risk_count（issues + findings 合计）
- 生成中文摘要

### 内部结构

```
_SEVERITY_ORDER = [RiskLevel.LOW, RiskLevel.MEDIUM, RiskLevel.HIGH, RiskLevel.CRITICAL]

def _upgrade_severity(current: RiskLevel) -> RiskLevel
def _downgrade_severity(current: RiskLevel) -> RiskLevel
def _calibrate_issues(issues, findings) -> list[LogicIssue]
def _calibrate_findings(findings) -> list[StrictCriticFinding]
def _build_calibration_summary(cal_issues, cal_findings) -> str
def calibrate_risks(issues, findings) -> RiskCalibrationResult
```

关键设计决策：
- `_upgrade_severity` 和 `_downgrade_severity` 使用 _SEVERITY_ORDER 列表做索引运算，不硬编码 if-else 链。
- 校准过程创建新的 model 实例（model_copy + update），不修改原始输入对象。
- SKIP 级别不参与校准（直接 pass through）。

---

## Step 4：新增 tests/test_strict_critic_agent.py

预计 10-12 个测试：

| 测试类 | 测试方法 | 覆盖规则 |
|---|---|---|
| TestConclusionWithoutEvidence | test_conclusion_exists_but_no_evidence | Rule 1 |
| TestConclusionWithoutEvidence | test_conclusion_with_evidence_no_finding | Rule 1 反例 |
| TestMethodWithoutDetail | test_method_summary_too_short | Rule 2 |
| TestMethodWithoutDetail | test_method_summary_adequate | Rule 2 反例 |
| TestOverclaimInAbstract | test_overclaim_detected | Rule 3 |
| TestOverclaimInAbstract | test_no_overclaim | Rule 3 反例 |
| TestLogicGapBetweenChapters | test_gap_detected_with_claims | Rule 4 |
| TestUnsupportedClaim | test_strong_claim_few_paragraphs | Rule 5 |
| TestAmplifyHighRisk | test_high_risk_amplified | Rule 6 |
| TestHealthyDocument | test_healthy_no_findings | 全规则反例 |
| TestEmptyInputs | test_empty_context_and_review | 边界 |
| TestDefaultFields | test_finding_defaults | schema 默认值 |

---

## Step 5：新增 tests/test_risk_calibrator.py

预计 10-12 个测试：

| 测试类 | 测试方法 | 覆盖规则 |
|---|---|---|
| TestCorroborationUpgrade | test_issue_upgraded_when_corroborated | Issue 校准 1 |
| TestCorroborationUpgrade | test_issue_not_upgraded_low_confidence | Issue 校准 1 边界 |
| TestStandaloneCap | test_standalone_high_downgraded | Issue 校准 2 |
| TestStandaloneCap | test_standalone_medium_unchanged | Issue 校准 2 反例 |
| TestLowConfidenceCap | test_low_confidence_capped | Finding 校准 1 |
| TestHighConfidenceBoost | test_high_confidence_boosted | Finding 校准 2 |
| TestHighConfidenceBoost | test_medium_confidence_unchanged | Finding 校准 2 反例 |
| TestPassThrough | test_normal_issue_unchanged | pass through |
| TestPassThrough | test_normal_finding_unchanged | pass through |
| TestStatistics | test_counts_and_summary | 统计 |
| TestEmptyInputs | test_empty_lists | 边界 |
| TestImmutability | test_original_objects_not_modified | 不可变性 |

---

## Step 6：验证

1. `py_compile` 三个修改/新增的源文件
2. `pytest tests/test_strict_critic_agent.py -q -vv`
3. `pytest tests/test_risk_calibrator.py -q -vv`
4. `pytest tests -q` 全量回归

预期：200 + ~22 = ~222 passed

---

## 文件变更清单

| 文件 | 操作 | 说明 |
|---|---|---|
| `backend/app/schemas/logic.py` | 修改 | 末尾追加 3 个新模型 |
| `backend/app/services/strict_critic_agent.py` | 新增 | 6 条规则的 standalone strict critic |
| `backend/app/services/risk_calibrator.py` | 新增 | 风险校准引擎 |
| `backend/tests/test_strict_critic_agent.py` | 新增 | ~12 个测试 |
| `backend/tests/test_risk_calibrator.py` | 新增 | ~12 个测试 |

不修改的文件：
- enums.py
- pipeline.py
- output generators
- API routes
- Worker
- DB models
- Frontend
- CLAUDE.md（实现完成后再更新 WORK_LOG.md）

---

## 实施顺序

1. schemas/logic.py 追加 3 个模型
2. strict_critic_agent.py 实现
3. test_strict_critic_agent.py 实现 + 运行
4. risk_calibrator.py 实现
5. test_risk_calibrator.py 实现 + 运行
6. 全量 pytest 回归
7. 更新 WORK_LOG.md
