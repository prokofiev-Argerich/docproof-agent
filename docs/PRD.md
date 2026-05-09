# DocProof Agent -- 产品需求文档

## 产品定位

DocProof Agent 是一个面向 `.docx` 长篇学术论文/报告的智能预审系统。

核心价值：帮助作者在提交前发现格式问题、语言表达问题和结构逻辑问题，提高论文质量。

## 已实现功能

1. `.docx` 文件上传与解析
2. 自然段切分与 9 种段落类型识别（正文/标题/公式/图题/表题/参考文献/空段/代码/未知）
3. 公式段保护，默认跳过语言审校（XML + 符号密度双重检测）
4. 基于 `academic_cn` 模板的格式规则检查
5. 学术语言审校：
   - Mock LLM 模式（默认，零成本）
   - OpenAI 兼容真实 LLM（可选，支持 OpenAI/DeepSeek/通义千问/vLLM 等）
6. 结构逻辑审查（`combined` 模式）：
   - 大纲构建与章节摘要
   - 全局逻辑问题检查（rule-based）
   - 严格审稿人规则检查（rule-based）
   - 风险校准
7. 三种输出文件：review docx、Excel 对照表、HTML 报告
8. 异步任务处理：FastAPI + PostgreSQL + Redis + Celery
9. Cooperative 任务控制：暂停 / 恢复 / 取消
10. 前端 MVP：上传、审校配置、任务进度轮询、结果下载

## MVP 不做（当前阶段）

- Word 插件 / Track Changes / Word comments
- PDF / `.doc` 输入
- 用户登录 / 权限系统
- 复杂公式数学验证

## 后续可能扩展

- strict_reviewer 独立模式（当前为枚举占位）
- 多 provider 原生协议（Anthropic、Gemini 等非 OpenAI 协议）
- 历史任务列表与文件生命周期管理
- 部署文档与 CI/CD
