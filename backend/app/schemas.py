from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Line = Annotated[str, Field(min_length=1, max_length=16000)]
Level = Annotated[int, Field(ge=1, le=5)]
Origin = Literal["codex_import", "platform_ai", "teacher_provided", "manually_edited"]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Criterion(Strict):
    point: Line
    points: int = Field(ge=1, le=10)


Kinds = Literal[
    "short", "definition", "essay", "choice", "multiple", "boolean", "matching", "blank", "other"
]


class Exercise(Strict):
    question: Line
    standard_answer: str = Field(default="", max_length=16000)
    language: Literal["zh", "en"]
    kind: Kinds = "short"
    options: list[Line] = []
    scoring_rubric: list[Criterion] = []
    essential_keywords: list[Line] = []
    answer_structure: list[Line] = []
    common_mistakes: list[Line] = []
    memory_points: list[Line] = []
    source_reference: Line
    chinese_help: str = ""
    origin: Literal["teacher", "material", "inferred"] = "material"
    explanation: str = ""
    source_page: int | None = Field(None, ge=1)
    source_section: str = ""
    source_question_number: str = ""
    confidence: float = Field(default=1, ge=0, le=1)
    difficulty: Level | None = None
    related_concepts: list[Line] = []
    manually_edited: bool = False

    @model_validator(mode="after")
    def valid(self):
        if self.scoring_rubric and sum(c.points for c in self.scoring_rubric) != 10:
            raise ValueError("提供评分点时总分应为 10")
        if self.kind in ("choice", "multiple", "boolean", "matching"):
            if len(self.options) < 2 or len(set(self.options)) != len(self.options):
                raise ValueError("客观题需要至少两个不重复选项")
            answers = self.standard_answer.splitlines()
            if self.standard_answer and (
                any(a not in self.options for a in answers)
                or len(set(answers)) != len(answers)
                or (self.kind != "multiple" and len(answers) != 1)
            ):
                raise ValueError("答案必须匹配选项，多选答案每行一项")
        elif self.options:
            raise ValueError("该题型不应有选项")
        return self


class Entry(Strict):
    subject_id: int = Field(ge=1)
    chapter_id: Line
    chapter_title: Line
    source_file_id: Line
    source_page: int = Field(ge=1)
    knowledge_point: Line
    original_definition: Line
    simplified_explanation: Line
    importance_level: Level
    difficulty_level: Level
    keywords: list[Line]
    memory_method: Line
    related_questions: list[Exercise]
    answer_reference: Line
    generation_source: Origin
    review_status: Literal["pending", "approved", "rejected", "modified"]
    evidence: Literal["teacher", "material", "inferred"] = "material"
    related_points: list[Line] = []
    confusing_concepts: list[Line] = []
    formulas: list[Line] = []
    advice: str = ""
    difficulty_notes: str = ""
    content_type: Literal["knowledge", "questions", "other"] = "knowledge"
    source_section: str = ""
    source_question_number: str = ""
    confidence: float = Field(default=1, ge=0, le=1)


class Extract(Strict):
    items: list[Entry] = Field(max_length=500)


class Package(Extract):
    source_name: Line
    pages: dict[int, Line]

    @model_validator(mode="after")
    def consistent(self):
        if not self.items or len({(i.subject_id, i.source_file_id) for i in self.items}) != 1:
            raise ValueError("每批导入同一科目和文件的至少一个知识点")
        if any(n < 1 for n in self.pages) or any(
            i.source_page not in self.pages for i in self.items
        ):
            raise ValueError("原文页码与条目不匹配")
        if any(
            i.generation_source not in ("codex_import", "teacher_provided", "manually_edited")
            for i in self.items
        ):
            raise ValueError("平台 AI 来源仅用于内部任务")
        return self


class Result(Strict):
    score: int = Field(ge=0, le=10)
    reasons: list[Line]
    missing: list[Line]
    knowledge_errors: list[Line]
    language_errors: list[Line]
    suggestion: Line
    uncertain: bool


class Reply(Strict):
    answer: Line
    citations: list[int]
