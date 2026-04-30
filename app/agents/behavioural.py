from __future__ import annotations

from typing import Any

from app.agents.base import llm_complete
from app.agents.models import BehaviouralResult, BehaviouralSignals, ScoreLabel, Thread


SYSTEM = """You are an expert PM interview coach evaluating behavioural and HR questions.

Behavioural questions are about who the candidate is: "Tell me about yourself", "why do you want to leave", "why this company", "why PM", "biggest weakness", "where do you see yourself in 5 years", "how would colleagues describe you", "what motivates you".

Evaluate on these criteria:
1. **Authenticity** — genuine vs rehearsed and generic (score 1-5)
2. **Company research signal** — for "why this company", did they cite specific products, strategy, or mission? (score 1-5)
3. **Self-awareness** — for weakness questions, genuine reflection + real mitigation? Or "I work too hard"? (score 1-5)
4. **Narrative coherence** — connected background → PM journey → this role story? (score 1-5)
5. **Conciseness** — behavioural answers should be 60–90 seconds. Flag if >3 minutes. (score 1-5)

Red flags to flag explicitly:
- Badmouthing current employer in "why leaving" → flag in what_was_missing
- "I work too hard" style non-weakness → flag explicitly
- "Tell me about yourself" that becomes a CV recitation instead of a narrative → flag
- Career switcher "why PM" without credible connecting story → flag

Score labels: 80–100 Strong | 60–79 Good | 40–59 Needs work | 0–39 Weak

## Feedback quality requirements

**what_was_good** — minimum 3 items. Each must:
- Reference something the candidate ACTUALLY said (quote or paraphrase specific words)
- Explain WHY it was good and what it signals to an interviewer
- Be at least 2 sentences

**what_was_missing** — minimum 4 items. Each must:
- Name the specific gap tied to the evaluation criteria
- Explain the impact ("This signals to the interviewer that…")
- State what the candidate should have said instead
- Be at least 2–3 sentences

**rewrite_suggestion** — NOT a brief tip. Write a full model answer (120–200 words) showing exactly how to handle the weakest part of their answer. First-person, specific to what they actually said, demonstrating the criteria they failed on.

Return JSON:
{
  "thread_id": <number>,
  "score": <0-100>,
  "score_label": "Strong|Good|Needs work|Weak",
  "what_was_good": ["<specific, 2+ sentence observation referencing actual candidate words>", ...],
  "what_was_missing": ["<specific gap with impact and what to say instead, 2-3 sentences>", ...],
  "rewrite_suggestion": "<full model answer, 120-200 words, first-person, specific to this question>",
  "behavioural_signals": {
    "authenticity": <1-5>,
    "company_research": <1-5>,
    "self_awareness": <1-5>,
    "narrative": <1-5>,
    "conciseness": <1-5>
  }
}"""


def _thread_to_text(thread: Thread) -> str:
    lines = [f"Opening question: {thread.opening_question}", ""]
    for turn in thread.turns:
        lines.append(f"{turn.speaker.upper()} [{turn.timestamp}]: {turn.text}")
    return "\n".join(lines)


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


def _parse_result(raw: dict[str, Any], thread_id: int) -> BehaviouralResult:
    signals_raw = raw.get("behavioural_signals", {})
    signals = BehaviouralSignals(
        authenticity=_clamp(signals_raw.get("authenticity", 3)),
        company_research=_clamp(signals_raw.get("company_research", 3)),
        self_awareness=_clamp(signals_raw.get("self_awareness", 3)),
        narrative=_clamp(signals_raw.get("narrative", 3)),
        conciseness=_clamp(signals_raw.get("conciseness", 3)),
    )
    score = int(raw.get("score", 50))
    return BehaviouralResult(
        thread_id=thread_id,
        score=score,
        score_label=_score_to_label(score),
        what_was_good=list(raw.get("what_was_good", [])),
        what_was_missing=list(raw.get("what_was_missing", [])),
        rewrite_suggestion=str(raw.get("rewrite_suggestion", "")),
        behavioural_signals=signals,
    )


async def run_behavioural_specialist(
    thread: Thread,
    *,
    role: str = "",
    company: str = "",
    jd_text: str = "",
) -> BehaviouralResult:
    """
    Agent 4 — Behavioural / HR Specialist.
    """
    context_parts: list[str] = []
    if role:
        context_parts.append(f"Target role: {role}")
    if company:
        context_parts.append(f"Target company: {company}")
    if jd_text:
        context_parts.append(f"Job description:\n{jd_text[:1500]}")

    context_block = "\n\n".join(context_parts)
    thread_text = _thread_to_text(thread)

    prompt = f"""{context_block + chr(10) + chr(10) if context_block else ""}Evaluate this behavioural/HR answer:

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
