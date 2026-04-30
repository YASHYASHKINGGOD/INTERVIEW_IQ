"""
Run the InterviewIQ agent pipeline on an existing session.

Reads utterances from:
  sessions/<session_id>/assemblyai/utterances.jsonl   (preferred)
  sessions/<session_id>/assemblyai/response.json      (fallback)

Writes report to:
  sessions/<session_id>/analysis/agent_report.json

Usage:
  python scripts/run_agents.py --session 20260403_083055_interview-20260403-1400
  python scripts/run_agents.py --session latest --candidate-speaker A
  python scripts/run_agents.py --session latest --role "Senior PM" --company "Flipkart"
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path

# Allow running from repo root without installing
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.agents.pipeline import (
    load_utterances_from_jsonl,
    load_utterances_from_response_json,
    run_pipeline,
)
from app.assemblyai_v2 import latest_session_id, load_dotenv
from app.session_store import SessionStore
from app.utils import ensure_directory


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run InterviewIQ agent pipeline on a session.")
    parser.add_argument("--session", default="latest", help="Session ID or 'latest'")
    parser.add_argument("--project-root", default=".", help="Project root (contains sessions/ and .env)")
    parser.add_argument(
        "--candidate-speaker",
        default="A",
        help="AssemblyAI speaker label for the candidate (default: A)",
    )
    parser.add_argument("--role", default="", help="Target role (e.g. 'Senior Product Manager')")
    parser.add_argument("--company", default="", help="Target company (e.g. 'Flipkart')")
    parser.add_argument("--jd", default="", help="Path to job description text file")
    parser.add_argument("--resume", default="", help="Path to candidate resume text file")
    return parser


def _load_text_file(path_str: str) -> str:
    if not path_str:
        return ""
    p = Path(path_str)
    if not p.exists():
        print(f"Warning: file not found: {p}", file=sys.stderr)
        return ""
    return p.read_text(encoding="utf-8")


async def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    project_root = Path(args.project_root).resolve()
    load_dotenv(project_root / ".env")

    # Require an LLM API key
    provider = os.getenv("INTERVIEWER_LLM", "openai").lower()
    if provider == "openai" and not os.getenv("OPENAI_API_KEY"):
        print("Error: OPENAI_API_KEY not set. Set it in .env or environment.", file=sys.stderr)
        return 2
    elif provider == "claude" and not os.getenv("ANTHROPIC_API_KEY"):
        print("Error: ANTHROPIC_API_KEY not set. Set it in .env or environment.", file=sys.stderr)
        return 2

    store = SessionStore(project_root / "sessions")

    session_id = args.session
    if session_id == "latest":
        session_id = latest_session_id(store)
    print(f"Session: {session_id}")

    session = store.load(session_id)
    session_root = session.root_dir

    # Load utterances — prefer assemblyai/utterances.jsonl
    utterances_jsonl = session_root / "assemblyai" / "utterances.jsonl"
    response_json = session_root / "assemblyai" / "response.json"

    if utterances_jsonl.exists():
        print(f"Loading utterances from {utterances_jsonl.name}")
        utterances = load_utterances_from_jsonl(utterances_jsonl)
    elif response_json.exists():
        print(f"Loading utterances from {response_json.name}")
        utterances = load_utterances_from_response_json(response_json)
    else:
        print(
            f"Error: No AssemblyAI utterances found in {session_root / 'assemblyai'}.\n"
            "Run the AssemblyAI transcription step first.",
            file=sys.stderr,
        )
        return 1

    print(f"Loaded {len(utterances)} utterances")

    # Determine all unique speaker labels from utterances
    all_speakers = sorted({u.speaker for u in utterances})
    candidate_label = args.candidate_speaker.upper()
    other_labels = [s for s in all_speakers if s != candidate_label]

    speaker_map: dict[str, str] = {candidate_label: "candidate"}
    for label in other_labels:
        speaker_map[label] = "interviewer"

    print(f"Speaker map: {speaker_map}")

    jd_text = _load_text_file(args.jd)
    resume_text = _load_text_file(args.resume)

    print("Starting agent pipeline...")
    print(f"  LLM provider: {provider}")
    if args.role:
        print(f"  Role: {args.role}")
    if args.company:
        print(f"  Company: {args.company}")

    report = await run_pipeline(
        utterances=utterances,
        speaker_map=speaker_map,
        session_id=session_id,
        role=args.role,
        company=args.company,
        jd_text=jd_text,
        resume_text=resume_text,
    )

    # Write output
    analysis_dir = ensure_directory(session_root / "analysis")
    output_path = analysis_dir / "agent_report.json"
    output_path.write_text(
        json.dumps(report.model_dump(), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    print(f"\nReport written to: {output_path}")

    # Print summary
    print(f"\n{'='*60}")
    print(f"Overall score: {report.overall.overall_score}/100")
    print(f"Questions analysed: {len(report.questions)}")
    for q in report.questions:
        print(f"  [{q.score:3d}] {q.question_type:20s}  {q.question_text[:60]}")
    if report.analysis_warnings:
        print(f"\nWarnings:")
        for w in report.analysis_warnings:
            print(f"  - {w}")
    print(f"\nTop gaps:")
    for gap in report.overall.top_gaps:
        print(f"  - {gap}")
    print(f"{'='*60}")

    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
