from abc import ABC, abstractmethod


class LogicLLMClient(ABC):
    @abstractmethod
    def summarize_paragraph(self, text: str, context: str | None = None) -> str:
        ...

    @abstractmethod
    def summarize_section(
        self, heading: str, para_summaries: list[str]
    ) -> tuple[str, list[str]]:
        ...

    @abstractmethod
    def summarize_chapter(
        self, heading: str, section_summaries: list[str]
    ) -> tuple[str, list[str]]:
        ...

    @abstractmethod
    def summarize_document(self, chapter_summaries: list[str]) -> str:
        ...
