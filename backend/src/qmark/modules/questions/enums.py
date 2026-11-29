"""题型封闭集合，供校验层与持久化层共用。"""

from enum import StrEnum


class QuestionType(StrEnum):
    """V1 支持的三种题型。"""

    SINGLE_CHOICE = "single_choice"
    SHORT_ANSWER = "short_answer"
    CONCEPT_DERIVATION = "concept_derivation"
