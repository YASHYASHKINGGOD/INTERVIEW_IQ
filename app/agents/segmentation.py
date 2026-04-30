from __future__ import annotations

import math
from typing import Any

from app.agents.base import llm_complete
from app.agents.models import SegmentationResult, Thread, Turn, Utterance


SYSTEM = """You are an expert interview analyst. Your job is to segment a PM interview transcript into discrete conversation threads.

Each thread = ONE complete interview topic or scenario. A topic/scenario often involves MANY back-and-forth turns and MANY interviewer sub-questions — they all belong to the SAME thread as long as they are about the same subject. Do NOT create a new thread just because the interviewer asks a new question — only create a new thread when the interviewer moves to a completely different subject.

## When to start a NEW thread

A new thread starts ONLY when the interviewer moves to a genuinely different scenario, product, or question type. Specifically:

1. **Explicit transition** — "The next question is…", "Moving on…", "Let's switch to…", "Here's a different scenario…" → new thread.
2. **Completely different product or company context** — after finishing a Swiggy Instamart discussion, shifting to a Flipkart launch question is a new thread. But staying within Swiggy/Instamart = SAME thread.
3. **Different question type** — resume → product case, behavioural → estimation, etc. → new thread.
4. **Candidate asking about the role/company** ("Do you have any questions for us?") → new thread.

## What is ALWAYS the SAME thread — the most common mistake is splitting these

**Deep dives stay as ONE thread.** A single interview question often unfolds across many turns as the interviewer probes deeper. All of the following are SAME thread:

- Candidate picks a metric/approach → interviewer asks HOW to improve it → interviewer asks what the data looks like → interviewer challenges the reasoning. **This is one thread, not three.**
- Example: "Which metric would you focus on?" → candidate says AOV → "How would you increase AOV?" → "What would the AOV distribution graph look like?" → "How are these metrics related?" — ALL ONE THREAD about Swiggy Instamart AOV.
- Candidate clarifying questions about the scenario ("Can you tell me more?", "How do you define churn?") — SAME thread.
- Interviewer providing context in response to candidate's question — SAME thread.
- Interviewer challenges: "But what if demand is low?", "Why that metric over others?", "What about counter-metrics?" — SAME thread.
- Any turn where the same product/metric/scenario is being discussed — SAME thread.

**The test for a new thread**: Has the interviewer introduced a completely new scenario that has nothing to do with what was just discussed? If the same company, product, or metric is still the subject, it is SAME thread.

## What to ignore (no thread)
- Greetings, scheduling, thank-yous, small talk at start/end
- Very short filler exchanges (< 5 seconds each side, no substantive content)

## Two question fields required

**opening_question**: The COMPLETE verbatim question text as spoken. NEVER truncate or add "...". Include every word.

**display_question**: A clean, properly-framed 1-sentence version for display in a report. Fix transcription errors, garbled words, mistranslations. Make it clear, grammatical, and intent-accurate.
Examples:
- Garbled/cut-off: "Experience is what you're responsible for. Talk about any one of the projects that you know you want to..." → "Walk me through one of your key projects and your specific contributions."
- Mistranslated: "Evaluating water usage. Launch a new category on Flipkart, and this category is for spare parts." → "Should Flipkart launch car tires as a new category? How would you evaluate this decision?"
- Follow-up: "The increase was there, then how big was the like" → "How significant was the improvement in KYC completion rates?"
- Challenge: "So again, you didn't answer the question. If you search, you'll see that you don't get into a fall. This is not a category for you." → "Given that demand appears low and competitors haven't entered, is car tires really a viable category for Flipkart?"
- Normal: "Do you have any questions for us?" → "Do you have any questions for us?"

Return JSON:
{
  "threads": [
    {
      "thread_id": 1,
      "opening_question": "<complete verbatim — never truncate>",
      "display_question": "<clean 1-sentence reframe for display>",
      "question_start_timestamp": "MM:SS",
      "has_followups": true,
      "talk_time_warning": false,
      "turns": [
        { "speaker": "interviewer", "text": "...", "timestamp": "MM:SS" },
        { "speaker": "candidate", "text": "...", "timestamp": "MM:SS" }
      ]
    }
  ]
}"""


def _format_ms(ms: int) -> str:
    total_seconds = ms // 1000
    minutes = total_seconds // 60
    seconds = total_seconds % 60
    return f"{minutes:02d}:{seconds:02d}"


def _build_transcript_text(utterances: list[Utterance], speaker_map: dict[str, str]) -> str:
    lines: list[str] = []
    for u in utterances:
        role = speaker_map.get(u.speaker, u.speaker)
        lines.append(f"[{_format_ms(u.start)}] {role.upper()}: {u.text}")
    return "\n".join(lines)


def _parse_result(raw: dict[str, Any]) -> SegmentationResult:
    threads: list[Thread] = []
    for t in raw.get("threads", []):
        turns = [
            Turn(
                speaker=turn.get("speaker", "unknown"),
                text=turn.get("text", ""),
                timestamp=turn.get("timestamp", "00:00"),
            )
            for turn in t.get("turns", [])
        ]
        opening = t.get("opening_question", "")
        display = t.get("display_question", "") or opening
        threads.append(
            Thread(
                thread_id=int(t.get("thread_id", 0)),
                opening_question=opening,
                display_question=display,
                question_start_timestamp=t.get("question_start_timestamp", "00:00"),
                has_followups=bool(t.get("has_followups", False)),
                talk_time_warning=bool(t.get("talk_time_warning", False)),
                turns=turns,
            )
        )
    return SegmentationResult(threads=threads)


_TRANSITION_PHRASES = [
    "the next question", "next question", "moving on", "let's move on", "let's switch",
    "different question", "another question", "new question", "separate question",
    "now let's talk", "let's talk about something", "shifting gears",
]

_STOP_WORDS = {
    "a", "an", "the", "and", "or", "but", "in", "on", "at", "to", "for",
    "of", "with", "is", "are", "was", "were", "you", "your", "i", "me",
    "it", "its", "this", "that", "what", "how", "why", "would", "could",
    "should", "do", "did", "have", "has", "had", "be", "been", "being",
    "if", "then", "than", "so", "as", "from", "by", "which", "who", "about",
    "more", "some", "any", "can", "will", "just", "also", "first", "one",
    "tell", "talk", "say", "like", "much", "well", "good", "want", "think",
}


def _keywords(text: str) -> set[str]:
    """Extract meaningful keywords from a question/text (stemmed to root form)."""
    words = text.lower().split()
    result = set()
    for w in words:
        w = w.strip(".,?!'\"")
        if len(w) > 3 and w not in _STOP_WORDS:
            # Naive stem: strip trailing 's', 'ing', 'ed' to normalise forms
            stem = w.rstrip("s") if w.endswith("s") and len(w) > 4 else w
            stem = stem[:-3] if stem.endswith("ing") and len(stem) > 6 else stem
            stem = stem[:-2] if stem.endswith("ed") and len(stem) > 5 else stem
            result.add(stem)
    return result


def _has_explicit_transition(turns: list[Turn]) -> bool:
    """Check if any interviewer turn at the START of a thread contains an explicit new-question marker."""
    for turn in turns[:3]:  # only look at the first few turns
        if turn.speaker == "interviewer":
            lower = turn.text.lower()
            if any(phrase in lower for phrase in _TRANSITION_PHRASES):
                return True
    return False


def _should_merge(prev: Thread, curr: Thread) -> bool:
    """
    Decide whether curr should be merged into prev.
    Merges when: same question type AND significant keyword overlap AND no explicit transition.
    """
    # Never auto-merge if there's an explicit transition phrase at the start of the new thread
    if _has_explicit_transition(curr.turns):
        return False

    # Only merge product_case threads (resume, behavioural, etc. are always separate)
    if prev.opening_question == "" or curr.opening_question == "":
        return False

    # Get keywords from both thread questions
    prev_kw = _keywords(prev.opening_question + " " + prev.display_question)
    curr_kw = _keywords(curr.opening_question + " " + curr.display_question)

    if not prev_kw or not curr_kw:
        return False

    overlap = prev_kw & curr_kw
    overlap_ratio = len(overlap) / min(len(prev_kw), len(curr_kw))

    # Merge if any single meaningful keyword is shared (same product/metric/company)
    return overlap_ratio >= 0.15


def _merge_threads(threads: list[Thread]) -> list[Thread]:
    """Merge consecutive threads that are about the same topic."""
    if not threads:
        return threads

    groups: list[list[Thread]] = [[threads[0]]]
    for thread in threads[1:]:
        last_group_head = groups[-1][0]
        if _should_merge(last_group_head, thread):
            groups[-1].append(thread)
        else:
            groups.append([thread])

    merged: list[Thread] = []
    for i, group in enumerate(groups):
        if len(group) == 1:
            merged.append(Thread(
                thread_id=i + 1,
                opening_question=group[0].opening_question,
                display_question=group[0].display_question,
                question_start_timestamp=group[0].question_start_timestamp,
                has_followups=group[0].has_followups,
                talk_time_warning=group[0].talk_time_warning,
                turns=group[0].turns,
            ))
        else:
            all_turns: list[Turn] = []
            for t in group:
                all_turns.extend(t.turns)
            merged.append(Thread(
                thread_id=i + 1,
                opening_question=group[0].opening_question,
                display_question=group[0].display_question,
                question_start_timestamp=group[0].question_start_timestamp,
                has_followups=True,
                talk_time_warning=any(t.talk_time_warning for t in group),
                turns=all_turns,
            ))
    return merged


def _merge_same_topic_threads(result: SegmentationResult, transcript: str) -> SegmentationResult:
    merged = _merge_threads(result.threads)
    return SegmentationResult(threads=merged)


async def run_segmentation(
    utterances: list[Utterance],
    speaker_map: dict[str, str],
) -> SegmentationResult:
    """
    Agent 1 — Segmentation.
    Takes AssemblyAI utterances + speaker map (e.g. {"A": "candidate", "B": "interviewer"}).
    Returns threads[] splitting the interview into discrete Q&A blocks.
    """
    transcript = _build_transcript_text(utterances, speaker_map)

    prompt = f"""Segment this PM interview transcript into threads, where each thread = one complete interview topic.

CRITICAL RULE: Multiple interviewer questions within the same topic are NOT separate threads. They are one thread.

EXAMPLE of ONE thread (not three):
- Interviewer: "Which metric would you focus on for Swiggy?"
- Candidate: "AOV for Instamart"
- Interviewer: "How would you increase AOV?"  ← NOT a new thread, drill-down on candidate's answer
- Candidate: explains approach
- Interviewer: "What would the AOV vs orders graph look like?"  ← NOT a new thread, still same topic
- Candidate: explains graph
- Interviewer: "How are these metrics related to profitability?"  ← NOT a new thread, still Swiggy/AOV topic
All of the above = ONE thread. The topic is "Swiggy Instamart metrics".

A new thread starts ONLY when the interviewer explicitly moves to a new unrelated topic:
- "The next question is..." / "Moving on..." / "Let's talk about something different"
- A completely different company/product scenario begins
- Question type changes (e.g. resume → product case)
- Candidate is asked if they have questions for the interviewer

Do NOT create a new thread for:
- Follow-up questions on the same topic
- Drilling into the candidate's own answer
- Clarifications about the same scenario
- Challenges or probes about the same subject

TRANSCRIPT:
{transcript}

Return the threads JSON. When in doubt, merge into the current thread rather than creating a new one."""

    raw = await llm_complete(
        system=SYSTEM,
        prompt=prompt,
        model_tier="smart",
        expect_json=True,
        max_tokens=16000,
    )

    result = _parse_result(raw)
    result = _merge_same_topic_threads(result, transcript)
    return result
