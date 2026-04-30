from __future__ import annotations

from typing import Any

from app.agents.base import llm_complete
from app.agents.models import ResumeResult, ResumeSignals, ScoreLabel, Thread


SYSTEM = """You are an expert PM interview coach evaluating resume/experience questions. Your feedback must be detailed, specific, and directly grounded in what the candidate actually said.

Evaluate the candidate's answer on these criteria:
1. **Quantification** — specific numbers, percentages, scale ("grew DAU 40% from 200K to 280K" vs "grew DAU significantly")
2. **Ownership language** — "I decided / I led / I owned" vs "we did / the team built"
3. **Depth over breadth** — deep on one example vs listing multiple surface-level projects
4. **Resume accuracy** — if resume provided, does answer match or expand on what's written? Discrepancies flagged.
5. **Role relevance** — does the example connect to the target role/company?
6. **Narrative coherence** — clear problem → action → outcome structure

Scoring scale for each signal: 1 (very weak) to 5 (excellent)
Overall score: 0–100

Score labels:
- 80–100: Strong
- 60–79: Good
- 40–59: Needs work
- 0–39: Weak

## Feedback quality requirements

**what_was_good** — minimum 3 items. Each must:
- Reference something the candidate ACTUALLY said (quote or paraphrase specific words)
- Explain WHY it was good and what it signals to an interviewer
- Be at least 2 sentences

**what_was_missing** — minimum 4 items. Each must:
- Name the specific gap (e.g. "No baseline metric given for the 40% increase")
- Explain the impact ("Without a baseline, the interviewer cannot assess the scale of the improvement")
- State what the candidate should have said instead
- Be at least 2–3 sentences

**rewrite_suggestion** — NOT a short tip. Write a full model answer paragraph (120–200 words) showing exactly how the candidate should have answered the weakest part. Use first-person ("I led…"), include specific numbers (make them plausible from what they said), show the problem → action → outcome structure. The rewrite should feel like a strong candidate's actual answer.

Return JSON:
{
  "thread_id": <number>,
  "score": <0-100>,
  "score_label": "Strong|Good|Needs work|Weak",
  "what_was_good": ["<specific, 2+ sentence observation referencing actual candidate words>", ...],
  "what_was_missing": ["<specific gap with impact and what to say instead, 2-3 sentences>", ...],
  "rewrite_suggestion": "<full model answer paragraph, 120-200 words, first-person, specific numbers, clear structure>",
  "resume_signals": {
    "quantification": <1-5>,
    "ownership_language": <1-5>,
    "depth": <1-5>,
    "relevance": <1-5>
  }
}"""


def _thread_to_text(thread: Thread) -> str:
    lines = [f"Opening question: {thread.opening_question}", ""]
    for turn in thread.turns:
        lines.append(f"{turn.speaker.upper()} [{turn.timestamp}]: {turn.text}")
    return "\n".join(lines)


def _parse_result(raw: dict[str, Any], thread_id: int) -> ResumeResult:
    signals_raw = raw.get("resume_signals", {})
    signals = ResumeSignals(
        quantification=_clamp(signals_raw.get("quantification", 3)),
        ownership_language=_clamp(signals_raw.get("ownership_language", 3)),
        depth=_clamp(signals_raw.get("depth", 3)),
        relevance=_clamp(signals_raw.get("relevance", 3)),
    )
    score = int(raw.get("score", 50))
    score_label: ScoreLabel = _score_to_label(score)
    return ResumeResult(
        thread_id=thread_id,
        score=score,
        score_label=score_label,
        what_was_good=list(raw.get("what_was_good", [])),
        what_was_missing=list(raw.get("what_was_missing", [])),
        rewrite_suggestion=str(raw.get("rewrite_suggestion", "")),
        resume_signals=signals,
    )


def _clamp(val: Any, lo: int = 1, hi: int = 5) -> int:
    try:
        return max(lo, min(hi, int(val)))
    except (TypeError, ValueError):
        return 3


def _score_to_label(score: int) -> ScoreLabel:
    if score >= 80:
        return "Strong"
    if score >= 60:
        return "Good"
    if score >= 40:
        return "Needs work"
    return "Weak"


async def run_resume_specialist(
    thread: Thread,
    *,
    role: str = "",
    company: str = "",
    jd_text: str = "",
    resume_text: str = "",
) -> ResumeResult:
    """
    Agent 3 — Resume Specialist.
    """
    context_parts: list[str] = []
    if role:
        context_parts.append(f"Target role: {role}")
    if company:
        context_parts.append(f"Target company: {company}")
    if jd_text:
        context_parts.append(f"Job description:\n{jd_text[:1500]}")
    if resume_text:
        context_parts.append(f"Candidate resume:\n{resume_text[:2000]}")

    context_block = "\n\n".join(context_parts)
    thread_text = _thread_to_text(thread)

    prompt = f"""{context_block + chr(10) + chr(10) if context_block else ""}Evaluate this resume/experience answer:

{thread_text}

Return your evaluation JSON."""

    raw = await llm_complete(
        system=SYSTEM,
        prompt=prompt,
        model_tier="smart",
        expect_json=True,
        max_tokens=8192,
    )

    return _parse_result(raw, thread.thread_id)
