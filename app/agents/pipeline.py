from __future__ import annotations

import asyncio
import json
import logging
import re
from pathlib import Path
from typing import Any

from app.agents.aggregator import run_aggregator
from app.agents.behavioural import run_behavioural_specialist
from app.agents.candidate_questions import run_candidate_questions_specialist
from app.agents.classifier import run_classifier
from app.agents.models import (
    AggregatorResult,
    BehaviouralResult,
    CandidateQuestionsResult,
    InterviewReport,
    ProductCaseResult,
    QuestionFeedback,
    ResumeResult,
    ScoreLabel,
    Thread,
    TranscriptTurn,
    Utterance,
)
from app.agents.product_case import run_product_case_specialist
from app.agents.resume import run_resume_specialist
from app.agents.segmentation import run_segmentation

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_TEXT_LINE_RE = re.compile(
    r"^\[(\d{1,2}:\d{2}:\d{2})\s*-\s*(\d{1,2}:\d{2}:\d{2})\]\s+([A-Za-z]):\s*(.*)"
)


def _hms_to_ms(hms: str) -> int:
    parts = hms.strip().split(":")
    h, m, s = int(parts[0]), int(parts[1]), int(parts[2])
    return (h * 3600 + m * 60 + s) * 1000


def load_utterances_from_text_transcript(path: Path) -> list[Utterance]:
    """
    Parse a plain-text transcript in the format:
      [HH:MM:SS - HH:MM:SS] SPEAKER: text
    Multi-line turns (continuation lines with no timestamp) are appended to the previous turn.
    Returns a list of Utterance objects ready for the agent pipeline.
    """
    utterances: list[Utterance] = []
    current: dict | None = None

    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line:
            continue
        m = _TEXT_LINE_RE.match(line)
        if m:
            if current:
                utterances.append(Utterance(**current))
            current = {
                "start": _hms_to_ms(m.group(1)),
                "end": _hms_to_ms(m.group(2)),
                "speaker": m.group(3).upper(),
                "text": m.group(4).strip(),
            }
        else:
            # Continuation line — append to the current turn's text
            if current:
                current["text"] = current["text"] + " " + line

    if current:
        utterances.append(Utterance(**current))

    return utterances


def load_utterances_from_jsonl(path: Path) -> list[Utterance]:
    utterances: list[Utterance] = []
    with path.open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            obj = json.loads(line)
            utterances.append(
                Utterance(
                    speaker=str(obj.get("speaker", "A")),
                    text=str(obj.get("text", "")),
                    start=int(obj.get("start", 0)),
                    end=int(obj.get("end", 0)),
                )
            )
    return utterances


def load_utterances_from_response_json(path: Path) -> list[Utterance]:
    data = json.loads(path.read_text(encoding="utf-8"))
    utterances: list[Utterance] = []
    for item in data.get("utterances", []):
        utterances.append(
            Utterance(
                speaker=str(item.get("speaker", "A")),
                text=str(item.get("text", "")),
                start=int(item.get("start", 0)),
                end=int(item.get("end", 0)),
            )
        )
    return utterances


def _score_to_label(score: int) -> ScoreLabel:
    if score >= 80:
        return "Strong"
    if score >= 60:
        return "Good"
    if score >= 40:
        return "Needs work"
    return "Weak"


def _thread_to_transcript_turns(thread: Thread) -> list[TranscriptTurn]:
    return [
        TranscriptTurn(speaker=t.speaker, text=t.text, timestamp=t.timestamp)
        for t in thread.turns
    ]


def _thread_candidate_seconds(thread: Thread, candidate_speaker: str) -> float:
    total = 0.0
    for turn in thread.turns:
        if turn.speaker == "candidate":
            total += 30.0  # approximate — turns don't carry duration in model
    return total


# ---------------------------------------------------------------------------
# Core pipeline
# ---------------------------------------------------------------------------

async def run_pipeline(
    utterances: list[Utterance],
    speaker_map: dict[str, str],
    *,
    session_id: str = "",
    role: str = "",
    company: str = "",
    jd_text: str = "",
    resume_text: str = "",
) -> InterviewReport:
    """
    Full 7-agent pipeline.

    speaker_map: maps AssemblyAI speaker labels to roles.
    Example: {"A": "candidate", "B": "interviewer"}
    """
    warnings: list[str] = []

    # -----------------------------------------------------------------------
    # Agent 1 — Segmentation
    # -----------------------------------------------------------------------
    logger.info("Running segmentation agent...")
    seg_result = await run_segmentation(utterances, speaker_map)
    threads = seg_result.threads

    if not threads:
        warnings.append("No interview threads were detected. Check that both speakers were captured.")
        return InterviewReport(
            session_id=session_id,
            speaker_map=speaker_map,
            questions=[],
            candidate_questions_feedback=None,
            overall=AggregatorResult(
                overall_score=0,
                universal_scores={"clarity": 1, "structure": 1, "specificity": 1, "confidence": 1, "conciseness": 1},  # type: ignore[arg-type]
                top_strengths=[],
                top_gaps=["No interview questions detected"],
                improvement_priorities=[],
                question_type_breakdown={},  # type: ignore[arg-type]
                talk_time_ratio={"candidate": 0.5, "interviewer": 0.5},
            ),
            analysis_warnings=warnings,
        )

    if len(threads) == 1:
        warnings.append("Only 1 question thread detected — feedback confidence is limited.")

    # -----------------------------------------------------------------------
    # Agent 2 — Classifier (sequential — must complete before specialists)
    # -----------------------------------------------------------------------
    logger.info(f"Running classifier on {len(threads)} threads...")
    classifier_tasks = [
        run_classifier(thread, preceding_type=threads[i - 1].display_question if i > 0 else None,
                       thread_index=i, total_threads=len(threads))
        for i, thread in enumerate(threads)
    ]
    classifier_results = await asyncio.gather(*classifier_tasks)
    classifications: dict[int, str] = {r.thread_id: r.type for r in classifier_results}

    # -----------------------------------------------------------------------
    # Separate threads by type
    # -----------------------------------------------------------------------
    resume_threads: list[Thread] = []
    behavioural_threads: list[Thread] = []
    product_case_threads: list[Thread] = []
    candidate_questions_thread: Thread | None = None
    general_threads: list[Thread] = []

    for thread in threads:
        qtype = classifications.get(thread.thread_id, "general")
        if qtype == "resume":
            resume_threads.append(thread)
        elif qtype == "behavioural":
            behavioural_threads.append(thread)
        elif qtype == "product_case":
            product_case_threads.append(thread)
        elif qtype == "candidate_questions":
            candidate_questions_thread = thread
        else:
            general_threads.append(thread)

    # -----------------------------------------------------------------------
    # Agents 3–6 — Specialists in parallel
    # -----------------------------------------------------------------------
    logger.info("Running specialist agents in parallel...")

    async def _resume_task(t: Thread) -> tuple[int, ResumeResult]:
        result = await run_resume_specialist(t, role=role, company=company, jd_text=jd_text, resume_text=resume_text)
        return t.thread_id, result

    async def _behavioural_task(t: Thread) -> tuple[int, BehaviouralResult]:
        result = await run_behavioural_specialist(t, role=role, company=company, jd_text=jd_text)
        return t.thread_id, result

    async def _product_case_task(t: Thread) -> tuple[int, ProductCaseResult]:
        result = await run_product_case_specialist(t, role=role, company=company, jd_text=jd_text)
        return t.thread_id, result

    async def _candidate_questions_task(t: Thread) -> CandidateQuestionsResult:
        return await run_candidate_questions_specialist(t, role=role, company=company, jd_text=jd_text)

    all_tasks: list[Any] = (
        [_resume_task(t) for t in resume_threads]
        + [_behavioural_task(t) for t in behavioural_threads]
        + [_product_case_task(t) for t in product_case_threads]
        + ([_candidate_questions_task(candidate_questions_thread)] if candidate_questions_thread else [])
    )

    specialist_results = await asyncio.gather(*all_tasks, return_exceptions=True)

    resume_results: dict[int, ResumeResult] = {}
    behavioural_results: dict[int, BehaviouralResult] = {}
    product_case_results: dict[int, ProductCaseResult] = {}
    candidate_questions_result: CandidateQuestionsResult | None = None

    result_idx = 0
    for thread in resume_threads:
        res = specialist_results[result_idx]
        result_idx += 1
        if isinstance(res, Exception):
            warnings.append(f"Thread {thread.thread_id} (resume): analysis failed — {res}")
        else:
            _, r = res
            resume_results[thread.thread_id] = r

    for thread in behavioural_threads:
        res = specialist_results[result_idx]
        result_idx += 1
        if isinstance(res, Exception):
            warnings.append(f"Thread {thread.thread_id} (behavioural): analysis failed — {res}")
        else:
            _, r = res
            behavioural_results[thread.thread_id] = r

    for thread in product_case_threads:
        res = specialist_results[result_idx]
        result_idx += 1
        if isinstance(res, Exception):
            warnings.append(f"Thread {thread.thread_id} (product_case): analysis failed — {res}")
        else:
            _, r = res
            product_case_results[thread.thread_id] = r

    if candidate_questions_thread:
        res = specialist_results[result_idx]
        result_idx += 1
        if isinstance(res, Exception):
            warnings.append(f"Candidate questions analysis failed — {res}")
        else:
            candidate_questions_result = res

    # -----------------------------------------------------------------------
    # Agent 7 — Aggregator
    # -----------------------------------------------------------------------
    logger.info("Running aggregator agent...")
    overall = await run_aggregator(
        threads=threads,
        classifications=classifications,
        resume_results=resume_results,
        behavioural_results=behavioural_results,
        product_case_results=product_case_results,
        candidate_questions_result=candidate_questions_result,
    )

    # -----------------------------------------------------------------------
    # Assemble per-question feedback objects
    # -----------------------------------------------------------------------
    questions: list[QuestionFeedback] = []
    for thread in threads:
        tid = thread.thread_id
        qtype = classifications.get(tid, "general")

        if tid in resume_results:
            r = resume_results[tid]
            questions.append(QuestionFeedback(
                thread_id=tid,
                question_text=thread.display_question or thread.opening_question,
                question_type="resume",
                has_followups=thread.has_followups,
                score=r.score,
                score_label=r.score_label,
                what_was_good=r.what_was_good,
                what_was_missing=r.what_was_missing,
                rewrite_suggestion=r.rewrite_suggestion,
                resume_signals=r.resume_signals,
                transcript_turns=_thread_to_transcript_turns(thread),
                talk_time_seconds=_thread_candidate_seconds(thread, "candidate"),
                follow_up_gap=not thread.has_followups,
            ))
        elif tid in behavioural_results:
            r2 = behavioural_results[tid]
            questions.append(QuestionFeedback(
                thread_id=tid,
                question_text=thread.display_question or thread.opening_question,
                question_type="behavioural",
                has_followups=thread.has_followups,
                score=r2.score,
                score_label=r2.score_label,
                what_was_good=r2.what_was_good,
                what_was_missing=r2.what_was_missing,
                rewrite_suggestion=r2.rewrite_suggestion,
                behavioural_signals=r2.behavioural_signals,
                transcript_turns=_thread_to_transcript_turns(thread),
                talk_time_seconds=_thread_candidate_seconds(thread, "candidate"),
                follow_up_gap=not thread.has_followups,
            ))
        elif tid in product_case_results:
            r3 = product_case_results[tid]
            questions.append(QuestionFeedback(
                thread_id=tid,
                question_text=thread.display_question or thread.opening_question,
                question_type="product_case",
                product_case_subtype=r3.product_case_subtype,
                has_followups=thread.has_followups,
                score=r3.score,
                score_label=r3.score_label,
                what_was_good=r3.what_was_good,
                what_was_missing=r3.what_was_missing,
                rewrite_suggestion=r3.rewrite_suggestion,
                framework_scores=r3.framework_scores,
                transcript_turns=_thread_to_transcript_turns(thread),
                talk_time_seconds=_thread_candidate_seconds(thread, "candidate"),
                follow_up_gap=not thread.has_followups,
            ))
        elif qtype == "candidate_questions" and candidate_questions_result:
            cq = candidate_questions_result
            questions.append(QuestionFeedback(
                thread_id=tid,
                question_text=thread.display_question or thread.opening_question,
                question_type="candidate_questions",
                has_followups=False,
                score=cq.score,
                score_label=_score_to_label(cq.score),
                what_was_good=cq.what_was_good,
                what_was_missing=cq.what_was_missing,
                rewrite_suggestion="\n".join(cq.example_strong_questions),
                transcript_turns=_thread_to_transcript_turns(thread),
                talk_time_seconds=_thread_candidate_seconds(thread, "candidate"),
                follow_up_gap=False,
            ))
        else:
            # general or failed threads — include with minimal info
            questions.append(QuestionFeedback(
                thread_id=tid,
                question_text=thread.display_question or thread.opening_question,
                question_type="general",
                has_followups=thread.has_followups,
                score=50,
                score_label="Needs work",
                what_was_good=[],
                what_was_missing=["Analysis unavailable for this question type"],
                rewrite_suggestion="",
                transcript_turns=_thread_to_transcript_turns(thread),
                talk_time_seconds=_thread_candidate_seconds(thread, "candidate"),
                follow_up_gap=not thread.has_followups,
            ))

    return InterviewReport(
        session_id=session_id,
        speaker_map=speaker_map,
        questions=questions,
        candidate_questions_feedback=candidate_questions_result,
        overall=overall,
        analysis_warnings=warnings,
    )
