from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Shared
# ---------------------------------------------------------------------------

QuestionType = Literal["resume", "behavioural", "product_case", "candidate_questions", "general"]

ProductCaseSubtype = Literal[
    "improvement",
    "design",
    "prioritisation",
    "favourite_product",
    "metrics",
    "estimation",
    "product_strategy",
    "root_cause_analysis",
]

ScoreLabel = Literal["Strong", "Good", "Needs work", "Weak"]


# ---------------------------------------------------------------------------
# Utterance (AssemblyAI input)
# ---------------------------------------------------------------------------

class Utterance(BaseModel):
    speaker: str          # "A", "B", etc.
    text: str
    start: int            # milliseconds
    end: int              # milliseconds

    @property
    def start_seconds(self) -> float:
        return self.start / 1000.0

    @property
    def end_seconds(self) -> float:
        return self.end / 1000.0


class Turn(BaseModel):
    speaker: str          # "candidate" or "interviewer"
    text: str
    timestamp: str        # "MM:SS" formatted


# ---------------------------------------------------------------------------
# Agent 1 — Segmentation output
# ---------------------------------------------------------------------------

class Thread(BaseModel):
    thread_id: int
    opening_question: str          # verbatim — used for specialist agent context
    display_question: str = ""     # clean reframe for UI display
    question_start_timestamp: str
    has_followups: bool
    talk_time_warning: bool
    turns: list[Turn]


class SegmentationResult(BaseModel):
    threads: list[Thread]


# ---------------------------------------------------------------------------
# Agent 2 — Classifier output
# ---------------------------------------------------------------------------

class ClassifierResult(BaseModel):
    thread_id: int
    type: QuestionType
    confidence: float = Field(ge=0.0, le=1.0)
    reasoning: str


# ---------------------------------------------------------------------------
# Agent 3 — Resume Specialist output
# ---------------------------------------------------------------------------

class ResumeSignals(BaseModel):
    quantification: int = Field(ge=1, le=5)
    ownership_language: int = Field(ge=1, le=5)
    depth: int = Field(ge=1, le=5)
    relevance: int = Field(ge=1, le=5)


class ResumeResult(BaseModel):
    thread_id: int
    score: int = Field(ge=0, le=100)
    score_label: ScoreLabel
    what_was_good: list[str]
    what_was_missing: list[str]
    rewrite_suggestion: str
    resume_signals: ResumeSignals


# ---------------------------------------------------------------------------
# Agent 4 — Behavioural Specialist output
# ---------------------------------------------------------------------------

class BehaviouralSignals(BaseModel):
    authenticity: int = Field(ge=1, le=5)
    company_research: int = Field(ge=1, le=5)
    self_awareness: int = Field(ge=1, le=5)
    narrative: int = Field(ge=1, le=5)
    conciseness: int = Field(ge=1, le=5)


class BehaviouralResult(BaseModel):
    thread_id: int
    score: int = Field(ge=0, le=100)
    score_label: ScoreLabel
    what_was_good: list[str]
    what_was_missing: list[str]
    rewrite_suggestion: str
    behavioural_signals: BehaviouralSignals


# ---------------------------------------------------------------------------
# Agent 5 — Product Case Specialist output
# ---------------------------------------------------------------------------

class CUSCMScores(BaseModel):
    clarify: int = Field(ge=1, le=5)
    user: int = Field(ge=1, le=5)
    solutions: int = Field(ge=1, le=5)
    criteria_and_prioritise: int = Field(ge=1, le=5)
    metrics: int = Field(ge=1, le=5)


class ProductCaseResult(BaseModel):
    thread_id: int
    product_case_subtype: ProductCaseSubtype
    score: int = Field(ge=0, le=100)
    score_label: ScoreLabel
    what_was_good: list[str]
    what_was_missing: list[str]
    rewrite_suggestion: str
    framework_scores: CUSCMScores | None = None  # only for improvement/design subtypes


# ---------------------------------------------------------------------------
# Agent 6 — Candidate Questions Specialist output
# ---------------------------------------------------------------------------

CandidateQuestionsScoreTier = Literal["Strong", "Good", "Needs work", "Critical gap"]


class CandidateQuestionsResult(BaseModel):
    thread_id: int
    score_tier: CandidateQuestionsScoreTier
    score: int = Field(ge=0, le=100)
    what_was_good: list[str]
    what_was_missing: list[str]
    example_strong_questions: list[str]


# ---------------------------------------------------------------------------
# Agent 7 — Aggregator output
# ---------------------------------------------------------------------------

class UniversalScores(BaseModel):
    clarity: int = Field(ge=1, le=5)
    structure: int = Field(ge=1, le=5)
    specificity: int = Field(ge=1, le=5)
    confidence: int = Field(ge=1, le=5)
    conciseness: int = Field(ge=1, le=5)


class QuestionTypeBreakdown(BaseModel):
    resume: int | None = None
    behavioural: int | None = None
    product_case: int | None = None
    candidate_questions: int | None = None
    general: int | None = None


class AggregatorResult(BaseModel):
    overall_score: int = Field(ge=0, le=100)
    universal_scores: UniversalScores
    top_strengths: list[str]
    top_gaps: list[str]
    improvement_priorities: list[str]
    question_type_breakdown: QuestionTypeBreakdown
    talk_time_ratio: dict[str, float]  # {"candidate": 0.65, "interviewer": 0.35}


# ---------------------------------------------------------------------------
# Per-question feedback (final combined output per thread)
# ---------------------------------------------------------------------------

class TranscriptTurn(BaseModel):
    speaker: str   # "candidate" or "interviewer"
    text: str
    timestamp: str


class QuestionFeedback(BaseModel):
    thread_id: int
    question_text: str
    question_type: QuestionType
    product_case_subtype: ProductCaseSubtype | None = None
    has_followups: bool
    score: int
    score_label: ScoreLabel
    what_was_good: list[str]
    what_was_missing: list[str]
    rewrite_suggestion: str
    framework_scores: CUSCMScores | None = None
    resume_signals: ResumeSignals | None = None
    behavioural_signals: BehaviouralSignals | None = None
    transcript_turns: list[TranscriptTurn] = Field(default_factory=list)
    talk_time_seconds: float
    follow_up_gap: bool
    user_notes: str | None = None
    type_corrected_by_user: bool = False


# ---------------------------------------------------------------------------
# Final report
# ---------------------------------------------------------------------------

class InterviewReport(BaseModel):
    session_id: str
    speaker_map: dict[str, str]       # {"A": "candidate", "B": "interviewer"}
    questions: list[QuestionFeedback]
    candidate_questions_feedback: CandidateQuestionsResult | None = None
    overall: AggregatorResult
    analysis_warnings: list[str] = Field(default_factory=list)
