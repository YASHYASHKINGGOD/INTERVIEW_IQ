from __future__ import annotations

from typing import Any

from app.agents.base import llm_complete
from app.agents.models import ClassifierResult, QuestionType, Thread


SYSTEM = """You are a PM interview classifier. Your job is to label each interview question thread with its type.

Question types:
- "resume": anchored to the candidate's SPECIFIC PAST WORK. Includes follow-up drill-downs on things the candidate actually did at a previous job. Key test: is the interviewer asking the candidate to explain or defend something from their own experience? Examples: "Tell me about a project", "how big was that improvement?", "how did you convince users to do X?" (when X is something they actually built), "what metrics did you move at Y?"
- "behavioural": about who the person is and their motivations. Examples: "Tell me about yourself", "why PM", "biggest weakness", "why do you want to leave"
- "product_case": hypothetical product thinking about a THIRD-PARTY or ABSTRACT scenario — NOT about the candidate's own past work. Examples: "How would you improve X (a product they don't work on)", "should company X launch Y", "estimate the market for Z", "DAU dropped — find out why" (for a hypothetical product)
- "candidate_questions": the segment where the candidate asks the interviewer about the role/company/team — whether or not the interviewer explicitly said "do you have any questions?". ALWAYS use this type if the candidate is asking the interviewer questions.
- "general": culture fit, hypothetical opinion questions, or anything that doesn't fit the above

Critical disambiguation — resume vs product_case:
- If the interviewer is asking "how did YOU do X at your company?" → resume
- If the interviewer is asking "how WOULD you do X at a hypothetical company?" → product_case
- Follow-up questions that drill into the candidate's actual past work → still resume
- A completely new scenario introduced (Flipkart tires, a new product to design, etc.) → product_case

Rules:
- If confidence < 0.6, use "general" rather than forcing a wrong category
- Multi-part questions: classify by the dominant type
- If the candidate is the one asking questions to the interviewer → always "candidate_questions"

Return a JSON object:
{
  "thread_id": <number>,
  "type": "<type>",
  "confidence": <0.0 to 1.0>,
  "reasoning": "<one sentence explaining the classification>"
}"""


def _thread_to_prompt(thread: Thread) -> str:
    lines = [f"Thread ID: {thread.thread_id}"]
    lines.append(f"Opening question: {thread.opening_question}")
    lines.append("")
    # Only send opening question + first candidate turn to keep this fast
    candidate_turns = [t for t in thread.turns if t.speaker == "candidate"]
    if candidate_turns:
        lines.append(f"First candidate answer: {candidate_turns[0].text[:800]}")
    return "\n".join(lines)


def _parse_result(raw: dict[str, Any], thread_id: int) -> ClassifierResult:
    raw_type = str(raw.get("type", "general"))
    valid_types: set[str] = {"resume", "behavioural", "product_case", "candidate_questions", "general"}
    question_type: QuestionType = raw_type if raw_type in valid_types else "general"  # type: ignore[assignment]

    confidence = float(raw.get("confidence", 0.5))
    if confidence < 0.6 and question_type != "candidate_questions":
        question_type = "general"

    return ClassifierResult(
        thread_id=thread_id,
        type=question_type,
        confidence=confidence,
        reasoning=str(raw.get("reasoning", "")),
    )


async def run_classifier(
    thread: Thread,
    preceding_type: str | None = None,
    thread_index: int = 0,
    total_threads: int = 1,
) -> ClassifierResult:
    """
    Agent 2 — Classifier.
    Takes a single thread and returns its question type + confidence.
    Runs sequentially before specialists fire.
    """
    context_lines = []
    if total_threads > 1:
        context_lines.append(f"This is thread {thread_index + 1} of {total_threads} in the interview.")
    if preceding_type:
        context_lines.append(f"The previous question was: \"{preceding_type}\"")
        if thread_index < total_threads - 2:
            context_lines.append("If the preceding question was about a candidate's past work and this question is a follow-up drill-down, it is likely also 'resume'.")
    context_block = "\n".join(context_lines)

    prompt = f"""Classify this interview thread.

{context_block + chr(10) if context_block else ""}{_thread_to_prompt(thread)}

Return the classification JSON."""

    raw = await llm_complete(
        system=SYSTEM,
        prompt=prompt,
        model_tier="fast",
        expect_json=True,
        max_tokens=512,
    )

    return _parse_result(raw, thread.thread_id)
