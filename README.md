# DocProof Agent

面向 `.docx` 长篇学术论文/报告的智能预审系统。

## 功能概述

- 上传 `.docx` 文件，解析文档结构
- 按自然段切分，识别段落类型（正文、标题、公式、图题、表题、参考文献等）
- 公式段自动保护，默认跳过
- 基于模板的格式规则检查
- LLM（或 mock LLM）学术语言审校
- 生成审阅文件：review docx（附录模式）、Excel 对照表、HTML 报告
- 原始文件永不修改

## 技术栈

- 后端：Python 3.11+ / FastAPI / SQLAlchemy / Celery / Redis / PostgreSQL
- 文档处理：python-docx / lxml / openpyxl
- 前端：Next.js / TypeScript / Tailwind CSS

## 快速启动

### 1. 启动基础设施

```bash
docker-compose up -d
```

### 2. 后端

```bash
cd backend
pip install -r requirements.txt
cp ../.env.example .env
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### 3. 验证

```bash
curl http://localhost:8000/api/health
# {"status":"ok","service":"docproof-agent"}
```

### 4. 运行测试

```bash
cd backend
pytest tests/ -v
```

### 5. 前端（第 7 轮实现）

```bash
cd frontend
npm install
npm run dev
```

## 项目结构

详见 CLAUDE.md 第 4 节。

## 开发阶段

| 轮次 | 内容 | 状态 |
|------|------|------|
| 第 0 轮 | 计划 | 完成 |
| 第 1 轮 | 骨架 + 契约文件 | 完成 |
| 第 2 轮 | docx 解析 + 分类 | 待开始 |
| 第 3 轮 | 格式检查 | 待开始 |
| 第 4 轮 | 语言审校 mock | 待开始 |
| 第 5 轮 | 统一 pipeline + 输出文件 | 待开始 |
| 第 6 轮 | API + DB + Celery | 待开始 |
| 第 7 轮 | 前端 MVP | 待开始 |
| 第 8 轮 | 结构逻辑与严格审稿人 | 待开始 |

## 文档

- [CLAUDE.md](CLAUDE.md) — 工程约束（最高优先级）
- [docs/PRD.md](docs/PRD.md) — 产品需求
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — 架构
- [docs/API.md](docs/API.md) — API 文档
- [docs/DATA_CONTRACTS.md](docs/DATA_CONTRACTS.md) — 数据契约
- [docs/PIPELINE.md](docs/PIPELINE.md) — Pipeline 文档
