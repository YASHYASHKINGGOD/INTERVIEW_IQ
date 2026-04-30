from __future__ import annotations

from typing import Any

from app.agents.base import llm_complete
from app.agents.models import CandidateQuestionsResult, CandidateQuestionsScoreTier, Thread


SYSTEM = """You are an expert PM interview coach evaluating the "candidate questions" segment.

The questions a PM candidate asks reveal their strategic thinking, company research depth, curiosity, and whether they are evaluating the company as much as the company is evaluating them. Weak questions — or no questions — are a significant negative signal.

Evaluation criteria:
1. **Did they ask any questions at all?** — "No, I think we covered everything" = Critical gap. Flag explicitly.
2. **Research signal** — do questions show specific knowledge of the company, product, team, or role?
3. **Strategic depth** — "How does the team decide what to build next quarter?" vs "What tools do you use?"
4. **Role clarity** — smart questions about success metrics, team structure, what good looks like in 90 days?
5. **Curiosity about challenges** — asking about real problems the team faces signals maturity
6. **Two-way evaluation** — are they evaluating the company, not just trying to impress?
7. **Quantity** — 1 generic question ≈ as weak as none. Strong = 2–4 substantive questions.

Score tiers:
- "Strong": 2–4 specific, researched questions showing strategic thinking. At least one references company context.
- "Good": 1–2 decent questions, somewhat specific, could be asked of any company
- "Needs work": generic questions only, no research signal
- "Critical gap": no questions asked, or candidate explicitly declined

Score: 0–100 (Strong ≈ 80–100, Good ≈ 60–79, Needs work ≈ 40–59, Critical gap ≈ 0–39)

Return JSON:
{
  "thread_id": <number>,
  "score_tier": "Strong|Good|Needs work|Critical gap",
  "score": <0-100>,
  "what_was_good": ["<observation>", ...],
  "what_was_missing": ["<gap>", ...],
  "example_strong_questions": ["<question 1>", "<question 2>"]
}

For example_strong_questions: tailor them to the role/company context if provided. Always provide exactly 2."""


def _thread_to_text(thread: Thread) -> str:
    lines = [f"Opening: {thread.opening_question}", ""]
    for turn in thread.turns:
        lines.append(f"{turn.speaker.upper()} [{turn.timestamp}]: {turn.text}")
    return "\n".join(lines)


_VALID_TIERS: set[str] = {"Strong", "Good", "Needs work", "Critical gap"}


def _parse_result(raw: dict[str, Any], thread_id: int) -> CandidateQuestionsResult:
    raw_tier = str(raw.get("score_tier", "Needs work"))
    tier: CandidateQuestionsScoreTier = raw_tier if raw_tier in _VALID_TIERS else "Needs work"  # type: ignore[assignment]

    examples = list(raw.get("example_strong_questions", []))[:2]
    while len(examples) < 2:
        examples.append("What does success look like in the first 90 days?")

    return CandidateQuestionsResult(
        thread_id=thread_id,
        score_tier=tier,
        score=int(raw.get("score", 50)),
        what_was_good=list(raw.get("what_was_good", [])),
        what_was_missing=list(raw.get("what_was_missing", [])),
        example_strong_questions=examples,
    )


async def run_candidate_questions_specialist(
    thread: Thread,
    *,
    role: str = "",
    company: str = "",
    jd_text: str = "",
) -> CandidateQuestionsResult:
    """
    Agent 6 — Candidate Questions Specialist.
    """
    context_parts: list[str] = []
    if role:
        context_parts.append(f"Target role: {role}")
    if company:
        context_parts.append(f"Target company: {company}")
    if jd_text:
        context_parts.append(f"Job description:\n{jd_text[:1000]}")

    context_block = "\n\n".join(context_parts)
    thread_text = _thread_to_text(thread)

    prompt = f"""{context_block + chr(10) + chr(10) if context_block else ""}Evaluate these candidate questions:

{thread_text}

Return your evaluation JSON."""

    raw = await llm_complete(
        system=SYSTEM,
        prompt=prompt,
        model_tier="smart",
        expect_json=True,
        max_tokens=4096,
    )

    return _parse_result(raw, thread.thread_id)
