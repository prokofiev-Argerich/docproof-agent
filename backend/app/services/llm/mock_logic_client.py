from app.services.llm.logic_base import LogicLLMClient


class MockLogicLLMClient(LogicLLMClient):
    def summarize_paragraph(self, text: str, context: str | None = None) -> str:
        if not text:
            return ""
        for sep in ("。", ".", "；"):
            idx = text.find(sep)
            if idx > 0:
                return text[: idx + 1]
        if len(text) > 50:
            return text[:50] + "..."
        return text

    def summarize_section(
        self, heading: str, para_summaries: list[str]
    ) -> tuple[str, list[str]]:
        n = len(para_summaries)
        first = para_summaries[0] if para_summaries else ""
        summary = f"本节({heading})包含{n}个段落。{first}"
        return summary, []

    def summarize_chapter(
        self, heading: str, section_summaries: list[str]
    ) -> tuple[str, list[str]]:
        n = len(section_summaries)
        first = section_summaries[0] if section_summaries else ""
        summary = f"本章({heading})包含{n}个小节。{first}"
        return summary, []

    def summarize_document(self, chapter_summaries: list[str]) -> str:
        n = len(chapter_summaries)
        first = chapter_summaries[0] if chapter_summaries else ""
        return f"全文共{n}章。{first}"
