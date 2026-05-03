from app.services.llm.mock_logic_client import MockLogicLLMClient


class TestMockSummarizeParagraph:
    def setup_method(self):
        self.client = MockLogicLLMClient()

    def test_extracts_first_sentence_chinese(self):
        text = "本文提出了一种方法。该方法基于深度学习。"
        result = self.client.summarize_paragraph(text)
        assert result == "本文提出了一种方法。"

    def test_extracts_first_sentence_english(self):
        text = "This paper proposes a method. It is based on deep learning."
        result = self.client.summarize_paragraph(text)
        assert result == "This paper proposes a method."

    def test_extracts_first_sentence_semicolon(self):
        text = "第一部分介绍背景；第二部分介绍方法"
        result = self.client.summarize_paragraph(text)
        assert result == "第一部分介绍背景；"

    def test_truncates_long_text(self):
        text = "这是一段没有句号的很长的文本" * 10
        result = self.client.summarize_paragraph(text)
        assert len(result) <= 54
        assert result.endswith("...")

    def test_short_text_returned_as_is(self):
        text = "短文本无句号"
        result = self.client.summarize_paragraph(text)
        assert result == text

    def test_empty_text(self):
        result = self.client.summarize_paragraph("")
        assert result == ""


class TestMockSummarizeSection:
    def setup_method(self):
        self.client = MockLogicLLMClient()

    def test_returns_summary_and_claims(self):
        summary, claims = self.client.summarize_section(
            "方法", ["提出了A方法。", "验证了B效果。"]
        )
        assert isinstance(summary, str)
        assert "方法" in summary
        assert "2" in summary
        assert isinstance(claims, list)

    def test_empty_summaries(self):
        summary, claims = self.client.summarize_section("空节", [])
        assert isinstance(summary, str)
        assert claims == []


class TestMockSummarizeChapter:
    def setup_method(self):
        self.client = MockLogicLLMClient()

    def test_returns_summary_and_claims(self):
        summary, claims = self.client.summarize_chapter(
            "绪论", ["本节介绍背景。"]
        )
        assert isinstance(summary, str)
        assert "绪论" in summary
        assert isinstance(claims, list)


class TestMockSummarizeDocument:
    def setup_method(self):
        self.client = MockLogicLLMClient()

    def test_returns_string(self):
        result = self.client.summarize_document(
            ["第一章摘要", "第二章摘要"]
        )
        assert isinstance(result, str)
        assert "2" in result

    def test_empty_chapters(self):
        result = self.client.summarize_document([])
        assert isinstance(result, str)
        assert "0" in result
