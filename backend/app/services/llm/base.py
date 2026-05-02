from abc import ABC, abstractmethod

from app.schemas.review import LanguageReviewInput, LanguageReviewResult


class LLMClient(ABC):
    @abstractmethod
    def review_language(self, input_data: LanguageReviewInput) -> LanguageReviewResult:
        ...
