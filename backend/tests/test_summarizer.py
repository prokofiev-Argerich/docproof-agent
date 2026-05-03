from app.core.enums import ParagraphType
from app.schemas.document import ParsedParagraph
from app.schemas.logic import DocumentLogicContext, DocumentOutline, HeadingNode
from app.services.llm.mock_logic_client import MockLogicLLMClient
from app.services.outline_builder import build_outline
from app.services.summarizer import build_summaries


def _make_para(
    uid: str,
    index: int,
    text: str,
    paragraph_type: ParagraphType,
    style_name: str | None = None,
    should_process: bool = False,
) -> ParsedParagraph:
    return ParsedParagraph(
        uid=uid,
        index=index,
        text=text,
        paragraph_type=paragraph_type,
        style_name=style_name,
        raw_xml="<w:p/>",
        should_process=should_process,
    )


class TestBuildSummaries:
    def test_empty_document(self):
        ctx = build_summaries([], DocumentOutline(), client=MockLogicLLMClient())
        assert ctx.paragraph_summaries == []
        assert ctx.section_summaries == []
        assert ctx.chapter_summaries == []
        assert ctx.document_summary == ""

    def test_single_section(self):
        paras = [
            _make_para("H1", 0, "绪论", ParagraphType.HEADING, "Heading 1"),
            _make_para("P1", 1, "本文提出了一种方法。该方法有效。", ParagraphType.BODY, should_process=True),
            _make_para("P2", 2, "实验结果表明效果良好。", ParagraphType.BODY, should_process=True),
        ]
        outline = build_outline(paras)
        ctx = build_summaries(paras, outline, client=MockLogicLLMClient())

        assert len(ctx.paragraph_summaries) == 2
        assert len(ctx.section_summaries) == 1
        assert len(ctx.chapter_summaries) == 1
        assert ctx.document_summary != ""

    def test_skips_non_processable(self):
        paras = [
            _make_para("H1", 0, "Ch", ParagraphType.HEADING, "Heading 1"),
            _make_para("P1", 1, "body text here。", ParagraphType.BODY, should_process=True),
            _make_para("F1", 2, "x=1", ParagraphType.FORMULA),
            _make_para("E1", 3, "", ParagraphType.EMPTY),
        ]
        outline = build_outline(paras)
        ctx = build_summaries(paras, outline, client=MockLogicLLMClient())

        uids = [ps.paragraph_uid for ps in ctx.paragraph_summaries]
        assert "P1" in uids
        assert "F1" not in uids
        assert "E1" not in uids

    def test_multi_chapter(self):
        paras = [
            _make_para("H1", 0, "第一章", ParagraphType.HEADING, "Heading 1"),
            _make_para("P1", 1, "第一章内容。", ParagraphType.BODY, should_process=True),
            _make_para("H2", 2, "第二章", ParagraphType.HEADING, "Heading 1"),
            _make_para("P2", 3, "第二章内容。", ParagraphType.BODY, should_process=True),
        ]
        outline = build_outline(paras)
        ctx = build_summaries(paras, outline, client=MockLogicLLMClient())

        assert len(ctx.chapter_summaries) == 2
        assert ctx.chapter_summaries[0].heading_text == "第一章"
        assert ctx.chapter_summaries[1].heading_text == "第二章"

    def test_document_logic_context_complete(self):
        paras = [
            _make_para("H1", 0, "绪论", ParagraphType.HEADING, "Heading 1"),
            _make_para("H2", 1, "背景", ParagraphType.HEADING, "Heading 2"),
            _make_para("P1", 2, "本文研究了某问题。", ParagraphType.BODY, should_process=True),
        ]
        outline = build_outline(paras)
        ctx = build_summaries(paras, outline, client=MockLogicLLMClient())

        assert isinstance(ctx, DocumentLogicContext)
        assert ctx.outline is not None
        assert len(ctx.paragraph_summaries) >= 1
        assert len(ctx.section_summaries) >= 1
        assert len(ctx.chapter_summaries) >= 1
        assert isinstance(ctx.document_summary, str)

    def test_custom_client_injection(self):
        client = MockLogicLLMClient()
        paras = [
            _make_para("H1", 0, "Ch", ParagraphType.HEADING, "Heading 1"),
            _make_para("P1", 1, "text。", ParagraphType.BODY, should_process=True),
        ]
        outline = build_outline(paras)
        ctx = build_summaries(paras, outline, client=client)
        assert len(ctx.paragraph_summaries) == 1

    def test_paragraph_summary_has_uid(self):
        paras = [
            _make_para("H1", 0, "Ch", ParagraphType.HEADING, "Heading 1"),
            _make_para("P001", 1, "内容文本。", ParagraphType.BODY, should_process=True),
        ]
        outline = build_outline(paras)
        ctx = build_summaries(paras, outline, client=MockLogicLLMClient())
        assert ctx.paragraph_summaries[0].paragraph_uid == "P001"

    def test_section_summary_has_heading_info(self):
        paras = [
            _make_para("H1", 0, "方法论", ParagraphType.HEADING, "Heading 1"),
            _make_para("P1", 1, "采用了实验方法。", ParagraphType.BODY, should_process=True),
        ]
        outline = build_outline(paras)
        ctx = build_summaries(paras, outline, client=MockLogicLLMClient())
        assert ctx.section_summaries[0].heading_uid == "H1"
        assert ctx.section_summaries[0].heading_text == "方法论"
        assert ctx.section_summaries[0].level == 1
