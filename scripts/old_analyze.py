"""
Launch the InterviewIQ analysis UI for a transcript file.

Usage:
  python scripts/analyze.py
  python scripts/analyze.py --transcript sessions/.../assemblyai_v2/transcript_english_dummy.txt
  python scripts/analyze.py --role "Senior PM" --company "Flipkart" --port 8766
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.analysis_ui import start_analysis_ui
from app.assemblyai_v2 import latest_session_id, load_dotenv
from app.session_store import SessionStore


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Launch InterviewIQ analysis UI.")
    parser.add_argument(
        "--transcript",
        help="Path to transcript text file. Defaults to the latest session's assemblyai_v2/transcript_english_dummy.txt",
    )
    parser.add_argument("--project-root", default=".", help="Project root directory.")
    parser.add_argument("--role", default="", help="Target role context.")
    parser.add_argument("--company", default="", help="Target company context.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8766)
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    project_root = Path(args.project_root).resolve()
    load_dotenv(project_root / ".env")

    if args.transcript:
        transcript_path = Path(args.transcript).resolve()
    else:
        # Default: latest session's assemblyai_v2/transcript_english_dummy.txt
        store = SessionStore(project_root / "sessions")
        try:
            session_id = latest_session_id(store)
        except FileNotFoundError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1
        transcript_path = (
            project_root / "sessions" / session_id / "assemblyai_v2" / "transcript_english_dummy.txt"
        )

    if not transcript_path.exists():
        print(f"Error: Transcript not found: {transcript_path}", file=sys.stderr)
        return 1

    # Check LLM key
    provider = os.getenv("INTERVIEWER_LLM", "openai").lower()
    if provider == "openai" and not os.getenv("OPENAI_API_KEY"):
        print("Error: OPENAI_API_KEY not set in .env or environment.", file=sys.stderr)
        return 2
    elif provider == "claude" and not os.getenv("ANTHROPIC_API_KEY"):
        print("Error: ANTHROPIC_API_KEY not set in .env or environment.", file=sys.stderr)
        return 2

    start_analysis_ui(
        transcript_path,
        host=args.host,
        port=args.port,
        role=args.role,
        company=args.company,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
