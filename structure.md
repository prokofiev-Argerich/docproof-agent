# DocProof Agent - Project Structure

> Generated on 2026-05-05. A concise file-tree reference for the entire project.

---

## Root

```text
docproof-agent/
  CLAUDE.md                 # Top-priority engineering constraints
  README.md                 # Setup, usage, FAQ
  docker-compose.yml        # PostgreSQL + Redis
  .env.example              # Environment template
  .gitignore

  docs/                     # Design docs
  storage/                  # Local file storage
  backend/                  # Python FastAPI + Celery
  frontend/                 # Next.js + TypeScript
```

---

## docs/

| File | Purpose |
|------|---------|
| PRD.md | Product requirements |
| ARCHITECTURE.md | System architecture |
| API.md | API contract |
| DATA_CONTRACTS.md | Schema definitions |
| PIPELINE.md | Pipeline stage design |
| WORK_LOG.md | Development log |
| plans/phase_8c_plan.md | Phase 8C implementation plan |

---

## storage/

```text
storage/
  uploads/     # Uploaded .docx files
  outputs/     # Generated review results (task_id subdirs)
```

---

## backend/

```text
backend/
  app/
    main.py                          # FastAPI entry

    core/
      config.py                      # Settings (Pydantic)
      enums.py                       # Global enums (ParagraphType, TaskStatus, ...)
      exceptions.py                  # Custom exceptions (TaskCancelled)
      logging.py

    api/
      routes/
        health.py                    # GET /api/health
        files.py                     # Upload / download
        tasks.py                     # Task CRUD + pause/resume/cancel
        downloads.py                 # Result file downloads

    db/
      base.py                        # SQLAlchemy declarative base
      session.py                     # DB session factory
      models.py                      # 6 tables (see below)

    schemas/
      document.py                    # ParsedParagraph, RunInfo, ParagraphFormatInfo
      paragraph.py
      format.py                      # FormatIssue
      review.py                      # LanguageIssue, LanguageReviewResult, StyleScore
      task.py                        # ReviewConfig
      output.py                      # ReviewPipelineResult
      logic.py                       # Phase 8 logic schemas

    services/
      pipeline.py                    # run_review_pipeline() - single entry
      document_parser.py             # docx -> paragraphs
      paragraph_classifier.py        # Type detection
      format_rule_engine.py          # Rule-based format checks
      prompt_builder.py              # LLM prompt construction
      language_review_engine.py      # Paragraph-level language review
      result_validator.py            # Output validation
      outline_builder.py             # Phase 8A: outline extraction
      summarizer.py                  # Phase 8A: section summaries
      global_logic_review_engine.py  # Phase 8B: global logic
      strict_critic_agent.py         # Phase 8C: strict reviewer
      risk_calibrator.py             # Phase 8C: risk calibration

      llm/
        base.py                      # LLM client interface
        mock_client.py               # Mock language review client
        openai_client.py             # OpenAI-compatible client
        factory.py                   # Client factory
        logic_base.py                # Logic LLM interface
        mock_logic_client.py         # Mock logic client
        logic_factory.py             # Logic client factory

      output/
        review_docx_generator.py     # AI_review.docx (appendix mode)
        review_table_generator.py    # AI_review_table.xlsx
        html_report_generator.py     # AI_report.html

    utils/
      inspect_docx.py                # CLI helper
      check_format.py                # CLI helper
      review_language.py             # CLI helper
      generate_review.py             # CLI helper

    config/
      style_templates/
        academic_cn.json             # Chinese academic format template

    workers/
      celery_app.py                  # Celery app config
      tasks.py                       # process_review_task() + _execute()

  tests/
    test_health.py
    test_paragraph_classifier.py
    test_format_rule_engine.py
    test_mock_language_review.py
    test_mock_logic_client.py
    test_openai_client.py
    test_llm_factory.py
    test_language_review_engine.py
    test_pipeline.py
    test_output_generators.py
    test_celery_worker.py
    test_api_files_tasks.py
    test_outline_builder.py
    test_summarizer.py
    test_global_logic_review_engine.py
    test_strict_critic_agent.py
    test_risk_calibrator.py

  requirements.txt
  Dockerfile
  .env
  test_llm_connection.py            # Quick LLM connectivity test
```

### Backend Database Models (6 tables)

| Table | Key Fields |
|-------|------------|
| documents | id, original_filename, file_path, file_size, paragraph_count, word_count, has_formula, has_table, has_image |
| review_tasks | id, document_id, status, previous_status, review_mode, review_strength, progress, total_paragraphs, processed_paragraphs, skipped_paragraphs, failed_paragraphs, started_at, finished_at, error_message |
| paragraphs | id, task_id, paragraph_uid, paragraph_index, paragraph_type, text, style_name, should_process, skip_reason, chapter_title, section_title, has_formula, has_table, has_image |
| review_results | id, task_id, paragraph_id, status, need_revision, revised_text, language_issues(JSON), suggestions(JSON), reasons(JSON), risk_level, error_message |
| format_issues | id, task_id, paragraph_id, issue_type, issue_name, actual_value, expected_value, severity, suggestion |
| output_files | id, task_id, file_type, filename, file_path |

---

## frontend/

```text
frontend/
  app/
    page.tsx                       # Upload page (root)
    layout.tsx                     # Root layout
    globals.css                    # Global styles

    tasks/
      [taskId]/
        page.tsx                   # Task progress page
        result/
          page.tsx                 # Result download page

  components/
    FileUpload.tsx                 # Drag-and-drop upload
    ReviewConfigForm.tsx           # Review mode / strength selector
    TaskProgress.tsx               # Progress bar + pause/resume/cancel
    ResultTabs.tsx                 # Result view tabs
    DownloadPanel.tsx              # Download buttons

  lib/
    api.ts                         # API client functions

  types/
    api.ts                         # Shared TypeScript types

  package.json
  tsconfig.json
  next.config.mjs
  tailwind.config.ts
  postcss.config.mjs
  Dockerfile
```

---

## Pipeline Stages

```text
1. parse_docx              -> ParsedParagraph[]
2. classify_paragraphs     -> ParagraphType
3. decide_should_process   -> should_process / skip_reason
4. run_format_checks       -> FormatIssue[]
5. run_language_review     -> LanguageReviewResult[]
6. validate_results
7. [Phase 8] build_outline + summarize_sections
8. [Phase 8] global_logic_review
9. [Phase 8] strict_critic_review
10. [Phase 8] risk_calibration
11. generate_review_docx
12. generate_review_table_xlsx
13. generate_html_report
```

---

## Output Files (per task)

```text
storage/outputs/{task_id}/
  {safe_name}_AI_review.docx      # Original + appendix
  {safe_name}_AI_review_table.xlsx # Paragraph comparison table
  {safe_name}_AI_report.html      # Summary report
```

---

## Key Contracts

- **Pipeline entry**: `run_review_pipeline(task_id, file_path, original_filename, config)`
- **Enums**: `backend/app/core/enums.py` (single source of truth)
- **Schemas**: `backend/app/schemas/*.py` (Pydantic models)
- **No websocket**: Frontend polls `GET /api/tasks/{task_id}`
- **Cooperative cancel**: Worker checks DB status at stage boundaries; does not kill Celery process
