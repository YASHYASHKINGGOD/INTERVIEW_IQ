from __future__ import annotations

from typing import Any

from app.agents.base import llm_complete
from app.agents.models import (
    AggregatorResult,
    BehaviouralResult,
    CandidateQuestionsResult,
    ProductCaseResult,
    QuestionTypeBreakdown,
    ResumeResult,
    Thread,
    UniversalScores,
)


SYSTEM = """You are a senior PM interview coach synthesising structured feedback from multiple specialist evaluators.

You will receive:
- A list of question threads (type, sub-type, score, key gaps)
- Universal signal observations
- Candidate questions feedback

Your job: synthesise into a final holistic report.

Rules:
- You never re-analyse the raw transcript — only the structured inputs provided
- overall_score = weighted average across all question scores (product_case questions weight 1.5x, others 1x)
- universal_scores: 1–5 scale for each of clarity, structure, specificity, confidence, conciseness — inferred from the specialist feedback patterns
- top_strengths: exactly 3 specific, referenced to actual answer content
- top_gaps: exactly 3 specific, prioritised by impact on hiring decision
- improvement_priorities: ranked list of exactly 3 things to work on before the next interview
- question_type_breakdown: average score per question type (null if no questions of that type)
- talk_time_ratio: {"candidate": <0.0-1.0>, "interviewer": <0.0-1.0>} — infer from talk_time_seconds in threads
- If overall_score > 90: still find at least 2 genuine, specific improvement areas
- If only 1 question detected: mark low confidence in a warning note (put it in top_gaps[2])

Return JSON:
{
  "overall_score": <0-100>,
  "universal_scores": {
    "clarity": <1-5>,
    "structure": <1-5>,
    "specificity": <1-5>,
    "confidence": <1-5>,
    "conciseness": <1-5>
  },
  "top_strengths": ["<strength 1>", "<strength 2>", "<strength 3>"],
  "top_gaps": ["<gap 1>", "<gap 2>", "<gap 3>"],
  "improvement_priorities": ["<priority 1>", "<priority 2>", "<priority 3>"],
  "question_type_breakdown": {
    "resume": <score or null>,
    "behavioural": <score or null>,
    "product_case": <score or null>,
    "candidate_questions": <score or null>,
    "general": <score or null>
  },
  "talk_time_ratio": {
    "candidate": <0.0-1.0>,
    "interviewer": <0.0-1.0>
  }
}"""


def _build_summary_input(
    threads: list[Thread],
    classifications: dict[int, str],
    resume_results: dict[int, ResumeResult],
    behavioural_results: dict[int, BehaviouralResult],
    product_case_results: dict[int, ProductCaseResult],
    candidate_questions_result: CandidateQuestionsResult | None,
) -> str:
    lines: list[str] = ["## Thread summaries", ""]

    for thread in threads:
        tid = thread.thread_id
        qtype = classifications.get(tid, "general")
        lines.append(f"### Thread {tid} — {qtype}")
        lines.append(f"Question: {thread.opening_question}")

        candidate_seconds = sum(
            (t.end if hasattr(t, "end") else 0) - (t.start if hasattr(t, "start") else 0)
            for t in thread.turns
            if t.speaker == "candidate"
        )
        lines.append(f"Has follow-ups: {thread.has_followups}")
        lines.append(f"Talk time warning: {thread.talk_time_warning}")

        if tid in resume_results:
            r = resume_results[tid]
            lines.append(f"Score: {r.score} ({r.score_label})")
            lines.append(f"Good: {r.what_was_good}")
            lines.append(f"Missing: {r.what_was_missing}")
        elif tid in behavioural_results:
            r2 = behavioural_results[tid]
            lines.append(f"Score: {r2.score} ({r2.score_label})")
            lines.append(f"Good: {r2.what_was_good}")
            lines.append(f"Missing: {r2.what_was_missing}")
        elif tid in product_case_results:
            r3 = product_case_results[tid]
            lines.append(f"Sub-type: {r3.product_case_subtype}")
            lines.append(f"Score: {r3.score} ({r3.score_label})")
            lines.append(f"Good: {r3.what_was_good}")
            lines.append(f"Missing: {r3.what_was_missing}")
            if r3.framework_scores:
                fs = r3.framework_scores
                lines.append(
                    f"CUSCM: C={fs.clarify} U={fs.user} S={fs.solutions} CP={fs.criteria_and_prioritise} M={fs.metrics}"
                )
        lines.append("")

    if candidate_questions_result:
        cq = candidate_questions_result
        lines.append("## Candidate questions")
        lines.append(f"Tier: {cq.score_tier} | Score: {cq.score}")
        lines.append(f"Good: {cq.what_was_good}")
        lines.append(f"Missing: {cq.what_was_missing}")

    return "\n".join(lines)


def _clamp_universal(val: Any) -> int:
    try:
        return max(1, min(5, int(val)))
    except (TypeError, ValueError):
        return 3


def _parse_result(raw: dict[str, Any]) -> AggregatorResult:
    us_raw = raw.get("universal_scores", {})
    universal = UniversalScores(
        clarity=_clamp_universal(us_raw.get("clarity", 3)),
        structure=_clamp_universal(us_raw.get("structure", 3)),
        specificity=_clamp_universal(us_raw.get("specificity", 3)),
        confidence=_clamp_universal(us_raw.get("confidence", 3)),
        conciseness=_clamp_universal(us_raw.get("conciseness", 3)),
    )

    breakdown_raw = raw.get("question_type_breakdown", {})

    def _opt_score(key: str) -> int | None:
        val = breakdown_raw.get(key)
        if val is None:
            return None
        try:
            return int(val)
        except (TypeError, ValueError):
            return None

    breakdown = QuestionTypeBreakdown(
        resume=_opt_score("resume"),
        behavioural=_opt_score("behavioural"),
        product_case=_opt_score("product_case"),
        candidate_questions=_opt_score("candidate_questions"),
        general=_opt_score("general"),
    )

    talk_raw = raw.get("talk_time_ratio", {})
    try:
        candidate_ratio = float(talk_raw.get("candidate", 0.5))
        interviewer_ratio = float(talk_raw.get("interviewer", 0.5))
    except (TypeError, ValueError):
        candidate_ratio, interviewer_ratio = 0.5, 0.5

    return AggregatorResult(
        overall_score=int(raw.get("overall_score", 50)),
        universal_scores=universal,
        top_strengths=list(raw.get("top_strengths", []))[:3],
        top_gaps=list(raw.get("top_gaps", []))[:3],
        improvement_priorities=list(raw.get("improvement_priorities", []))[:3],
        question_type_breakdown=breakdown,
        talk_time_ratio={"candidate": candidate_ratio, "interviewer": interviewer_ratio},
    )


async def run_aggregator(
    threads: list[Thread],
    classifications: dict[int, str],
    resume_results: dict[int, ResumeResult],
    behavioural_results: dict[int, BehaviouralResult],
    product_case_results: dict[int, ProductCaseResult],
    candidate_questions_result: CandidateQuestionsResult | None,
) -> AggregatorResult:
    """
    Agent 7 — Aggregator.
    Never sees the raw transcript. Only structured specialist outputs.
    """
    summary_input = _build_summary_input(
        threads=threads,
        classifications=classifications,
        resume_results=resume_results,
        behavioural_results=behavioural_results,
        product_case_results=product_case_results,
        candidate_questions_result=candidate_questions_result,
    )

    prompt = f"""Synthesise these specialist evaluations into a final interview report.

{summary_input}

Return the aggregated report JSON."""

    raw = await llm_complete(
        system=SYSTEM,
        prompt=prompt,
        model_tier="smart",
        expect_json=True,
        max_tokens=4096,
    )

    return _parse_result(raw)
