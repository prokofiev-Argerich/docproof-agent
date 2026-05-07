"""Tests for language_review_engine progress_callback."""
from unittest.mock import MagicMock

import pytest

from app.core.enums import ParagraphType, RiskLevel, ReviewStrength
from app.core.exceptions import TaskCancelled
from app.schemas.document import ParsedParagraph
from app.schemas.review import LanguageReviewResult
from app.services.language_review_engine import run_language_review


def _make_para(
    uid: str,
    text: str,
    ptype: ParagraphType = ParagraphType.BODY,
    should_process: bool = True,
) -> ParsedParagraph:
    return ParsedParagraph(
        uid=uid,
        index=0,
        text=text,
        style_name="Normal",
        paragraph_type=ptype,
        raw_xml="<w:p/>",
        has_formula=False,
        has_image=False,
        has_table=False,
        should_process=should_process,
        skip_reason=None,
    )


class MockClient:
    def review_language(self, input_data):
        return LanguageReviewResult(
            paragraph_uid=input_data.paragraph_uid,
            status="success",
            need_revision=False,
            original_text=input_data.current_text,
            risk_level=RiskLevel.LOW,
        )


class TestProgressCallback:
    def test_callback_called_per_body_paragraph(self):
        cb = MagicMock()
        paras = [
            _make_para("p1", "第一段正文。"),
            _make_para("p2", "第二段正文。", ptype=ParagraphType.HEADING, should_process=False),
            _make_para("p3", "第三段正文。"),
        ]
        run_language_review(
            paras,
            client=MockClient(),
            progress_callback=cb,
        )

        assert cb.call_count == 2
        cb.assert_any_call(6, 12, 1, 2)
        cb.assert_any_call(12, 12, 2, 2)

    def test_callback_skips_non_body(self):
        cb = MagicMock()
        paras = [
            _make_para("p1", "标题", ptype=ParagraphType.HEADING, should_process=False),
            _make_para("p2", "公式", ptype=ParagraphType.FORMULA, should_process=False),
        ]
        run_language_review(
            paras,
            client=MockClient(),
            progress_callback=cb,
        )
        cb.assert_not_called()

    def test_callback_includes_error_results(self):
        class ErrorClient:
            def review_language(self, input_data):
                raise RuntimeError("boom")

        cb = MagicMock()
        paras = [_make_para("p1", "正文一段。")]
        run_language_review(
            paras,
            client=ErrorClient(),
            progress_callback=cb,
        )
        assert cb.call_count == 1
        cb.assert_called_with(5, 5, 1, 1)

    def test_total_chars_only_counts_body_should_process(self):
        cb = MagicMock()
        paras = [
            _make_para("p1", "正文A。"),
            _make_para("p2", "正文B。", should_process=False),
            _make_para("p3", "正文C。"),
        ]
        run_language_review(
            paras,
            client=MockClient(),
            progress_callback=cb,
        )

        # p2 should_process=False, so only p1 and p3 count
        assert cb.call_count == 2
        # total_chars = len("正文A。") + len("正文C。") = 4 + 4 = 8
        cb.assert_any_call(4, 8, 1, 2)
        cb.assert_any_call(8, 8, 2, 2)

    def test_no_callback_when_none(self):
        paras = [_make_para("p1", "正文。")]
        # should not raise
        run_language_review(paras, client=MockClient(), progress_callback=None)

    def test_empty_document(self):
        cb = MagicMock()
        run_language_review([], client=MockClient(), progress_callback=cb)
        cb.assert_not_called()


class TestControlCallback:
    def test_control_callback_called_per_body_paragraph(self):
        cb = MagicMock()
        paras = [
            _make_para("p1", "第一段正文。"),
            _make_para("p2", "标题。", ptype=ParagraphType.HEADING, should_process=False),
            _make_para("p3", "第三段正文。"),
        ]
        run_language_review(
            paras,
            client=MockClient(),
            control_callback=cb,
        )
        # Called once per BODY paragraph that gets processed
        assert cb.call_count == 2

    def test_control_callback_skips_non_body(self):
        cb = MagicMock()
        paras = [
            _make_para("p1", "标题", ptype=ParagraphType.HEADING, should_process=False),
            _make_para("p2", "公式", ptype=ParagraphType.FORMULA, should_process=False),
        ]
        run_language_review(
            paras,
            client=MockClient(),
            control_callback=cb,
        )
        cb.assert_not_called()

    def test_control_callback_called_before_llm(self):
        """control_callback must be called before the LLM client is invoked."""
        sequence = []

        class TrackingClient:
            def review_language(self, input_data):
                sequence.append(("llm", input_data.paragraph_uid))
                return LanguageReviewResult(
                    paragraph_uid=input_data.paragraph_uid,
                    status="success",
                    need_revision=False,
                    original_text=input_data.current_text,
                    risk_level=RiskLevel.LOW,
                )

        def control_cb():
            sequence.append(("control", None))

        paras = [
            _make_para("p1", "正文一。"),
            _make_para("p2", "正文二。"),
        ]
        run_language_review(
            paras,
            client=TrackingClient(),
            control_callback=control_cb,
        )
        # Each ("control", None) must precede its corresponding ("llm", ...) call
        assert sequence == [
            ("control", None),
            ("llm", "p1"),
            ("control", None),
            ("llm", "p2"),
        ]

    def test_control_callback_raises_task_cancelled_stops_processing(self):
        """When control_callback raises TaskCancelled, processing stops immediately."""
        client_mock = MagicMock()
        client_mock.review_language.side_effect = lambda inp: LanguageReviewResult(
            paragraph_uid=inp.paragraph_uid,
            status="success",
            need_revision=False,
            original_text=inp.current_text,
            risk_level=RiskLevel.LOW,
        )

        call_count = {"n": 0}

        def control_cb():
            call_count["n"] += 1
            if call_count["n"] >= 2:
                raise TaskCancelled()

        paras = [
            _make_para("p1", "正文一。"),
            _make_para("p2", "正文二。"),
            _make_para("p3", "正文三。"),
        ]
        with pytest.raises(TaskCancelled):
            run_language_review(
                paras,
                client=client_mock,
                control_callback=control_cb,
            )
        # Only the first paragraph should have been sent to the LLM
        assert client_mock.review_language.call_count == 1

    def test_no_control_callback_when_none(self):
        paras = [_make_para("p1", "正文。")]
        # should not raise
        run_language_review(paras, client=MockClient(), control_callback=None)
