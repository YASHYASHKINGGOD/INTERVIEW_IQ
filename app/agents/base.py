from __future__ import annotations

import json
import os
from typing import Any


# Model IDs
CLAUDE_FAST = "claude-haiku-4-5-20251001"
CLAUDE_SMART = "claude-sonnet-4-6"
OPENAI_FAST = "gpt-4o-mini"
OPENAI_SMART = "gpt-4o"


def _provider() -> str:
    return os.getenv("INTERVIEWER_LLM", "openai").lower()


async def llm_complete(
    *,
    system: str,
    prompt: str,
    model_tier: str = "smart",  # "fast" or "smart"
    expect_json: bool = True,
    max_tokens: int = 4096,
) -> Any:
    """
    Single async LLM call. Returns parsed dict/list if expect_json=True, else raw string.
    Provider is selected via INTERVIEWER_LLM env var ("claude" or "openai").
    """
    provider = _provider()

    if provider == "openai":
        return await _openai_complete(
            system=system,
            prompt=prompt,
            model=OPENAI_FAST if model_tier == "fast" else OPENAI_SMART,
            expect_json=expect_json,
            max_tokens=max_tokens,
        )
    else:
        return await _claude_complete(
            system=system,
            prompt=prompt,
            model=CLAUDE_FAST if model_tier == "fast" else CLAUDE_SMART,
            expect_json=expect_json,
            max_tokens=max_tokens,
        )


async def _claude_complete(
    *,
    system: str,
    prompt: str,
    model: str,
    expect_json: bool,
    max_tokens: int,
) -> Any:
    try:
        import anthropic
    except ImportError as exc:
        raise RuntimeError(
            "anthropic package not installed. Run: pip install anthropic"
        ) from exc

    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        raise RuntimeError("ANTHROPIC_API_KEY not set in environment.")

    client = anthropic.AsyncAnthropic(api_key=api_key)

    extra = {}
    if expect_json:
        extra["system"] = system + "\n\nRespond with valid JSON only. No markdown, no explanation, no code fences."
    else:
        extra["system"] = system

    message = await client.messages.create(
        model=model,
        max_tokens=max_tokens,
        system=extra["system"],
        messages=[{"role": "user", "content": prompt}],
    )

    if message.stop_reason == "max_tokens":
        raise RuntimeError(
            f"LLM response was truncated (hit max_tokens={max_tokens}). "
            "Increase max_tokens or shorten the prompt."
        )

    raw = message.content[0].text.strip()

    if not expect_json:
        return raw

    # Strip accidental markdown fences
    if raw.startswith("```"):
        lines = raw.splitlines()
        raw = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])

    return json.loads(raw)


async def _openai_complete(
    *,
    system: str,
    prompt: str,
    model: str,
    expect_json: bool,
    max_tokens: int,
) -> Any:
    try:
        from openai import AsyncOpenAI
    except ImportError as exc:
        raise RuntimeError(
            "openai package not installed. Run: pip install openai"
        ) from exc

    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY not set in environment.")

    client = AsyncOpenAI(api_key=api_key)
    kwargs: dict[str, Any] = {
        "model": model,
        "max_tokens": max_tokens,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": prompt},
        ],
    }
    if expect_json:
        kwargs["response_format"] = {"type": "json_object"}

    response = await client.chat.completions.create(**kwargs)
    choice = response.choices[0]

    if choice.finish_reason == "length":
        raise RuntimeError(
            f"LLM response was truncated (hit max_tokens={max_tokens}). "
            "Increase max_tokens or shorten the prompt."
        )

    raw = choice.message.content.strip()

    if not expect_json:
        return raw

    return json.loads(raw)
