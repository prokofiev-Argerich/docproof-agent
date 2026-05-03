from app.core.enums import ParagraphType
from app.schemas.document import ParsedParagraph
from app.schemas.logic import (
    ChapterSummary,
    DocumentLogicContext,
    DocumentOutline,
    HeadingNode,
    ParagraphSummaryItem,
    SectionSummary,
)
from app.services.llm.logic_base import LogicLLMClient
from app.services.llm.logic_factory import get_logic_llm_client


def _collect_section_summaries(
    node: HeadingNode,
    para_summary_map: dict[str, str],
    client: LogicLLMClient,
    section_results: list[SectionSummary],
) -> list[str]:
    child_section_texts: list[str] = []

    for child in node.children:
        child_texts = _collect_section_summaries(
            child, para_summary_map, client, section_results
        )
        child_section_texts.extend(child_texts)

    para_sums = [
        para_summary_map[uid]
        for uid in node.body_paragraph_uids
        if uid in para_summary_map
    ]

    all_summaries = para_sums + child_section_texts

    if all_summaries:
        summary_text, key_claims = client.summarize_section(
            node.text, all_summaries
        )
    else:
        summary_text = f"本节（{node.text}）无可审校正文段落。"
        key_claims = []

    section = SectionSummary(
        heading_uid=node.paragraph_uid,
        heading_text=node.text,
        level=node.level,
        summary=summary_text,
        paragraph_count=len(node.body_paragraph_uids),
        key_claims=key_claims,
    )
    section_results.append(section)

    return [summary_text]


def build_summaries(
    paragraphs: list[ParsedParagraph],
    outline: DocumentOutline,
    client: LogicLLMClient | None = None,
) -> DocumentLogicContext:
    if client is None:
        client = get_logic_llm_client()

    para_summaries: list[ParagraphSummaryItem] = []
    para_summary_map: dict[str, str] = {}

    for para in paragraphs:
        if para.paragraph_type != ParagraphType.BODY or not para.should_process:
            continue
        summary_text = client.summarize_paragraph(para.text)
        item = ParagraphSummaryItem(
            paragraph_uid=para.uid,
            summary=summary_text,
            word_count=len(para.text),
        )
        para_summaries.append(item)
        para_summary_map[para.uid] = summary_text

    section_results: list[SectionSummary] = []
    chapter_summaries: list[ChapterSummary] = []

    for root in outline.roots:
        section_texts = _collect_section_summaries(
            root, para_summary_map, client, section_results
        )

        chapter_text, chapter_claims = client.summarize_chapter(
            root.text, section_texts
        )

        chapter = ChapterSummary(
            heading_uid=root.paragraph_uid,
            heading_text=root.text,
            summary=chapter_text,
            section_count=len(root.children),
            key_claims=chapter_claims,
        )
        chapter_summaries.append(chapter)

    doc_summary = ""
    if chapter_summaries:
        chapter_texts = [c.summary for c in chapter_summaries]
        doc_summary = client.summarize_document(chapter_texts)

    return DocumentLogicContext(
        outline=outline,
        paragraph_summaries=para_summaries,
        section_summaries=section_results,
        chapter_summaries=chapter_summaries,
        document_summary=doc_summary,
    )
