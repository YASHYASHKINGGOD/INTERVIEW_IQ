from __future__ import annotations

import argparse
from pathlib import Path

from app.assemblyai_v2 import latest_session_id, resolve_api_key, run_transcription, run_translation
from app.console import Console
from app.environment import SetupError, ensure_macos, ensure_supported_python
from app.session_store import SessionStore


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="AssemblyAI v2 workflow: transcribe first, then translate the completed transcript."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    def add_common_arguments(target: argparse.ArgumentParser) -> None:
        target.add_argument("--session", help="Session id to process. Defaults to the latest session.")
        target.add_argument("--project-root", default=".", help="Project root containing .env and sessions/")
        target.add_argument("--api-key", help="AssemblyAI API key. Falls back to ASSEMBLYAI_API_KEY env var.")

    transcribe = subparsers.add_parser("transcribe", help="Transcribe and diarize with AssemblyAI, no translation.")
    add_common_arguments(transcribe)
    transcribe.add_argument(
        "--poll-seconds",
        type=int,
        default=5,
        help="Polling interval while waiting for AssemblyAI to finish transcription.",
    )

    translate = subparsers.add_parser("translate", help="Translate an existing v2 transcript into English.")
    add_common_arguments(translate)
    translate.add_argument("--target-language", default="en", help="Translation target language. Defaults to en.")
    translate.add_argument(
        "--formal",
        action="store_true",
        help="Request a more formal translation style when AssemblyAI supports it.",
    )

    run_all = subparsers.add_parser(
        "run-all",
        help="Run the v2 transcription step first, then translate the completed transcript.",
    )
    add_common_arguments(run_all)
    run_all.add_argument(
        "--poll-seconds",
        type=int,
        default=5,
        help="Polling interval while waiting for AssemblyAI to finish transcription.",
    )
    run_all.add_argument("--target-language", default="en", help="Translation target language. Defaults to en.")
    run_all.add_argument(
        "--formal",
        action="store_true",
        help="Request a more formal translation style when AssemblyAI supports it.",
    )
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    console = Console(use_rich=True)

    try:
        ensure_macos()
        ensure_supported_python()
        project_root = Path(args.project_root).resolve()
        api_key = resolve_api_key(project_root, args.api_key)
        store = SessionStore(project_root / "sessions")
        session_id = args.session or latest_session_id(store)

        console.print(f"Using session {session_id}")
        if args.command == "transcribe":
            output_dir = run_transcription(
                store=store,
                session_id=session_id,
                api_key=api_key,
                poll_seconds=args.poll_seconds,
                console=console,
            )
            console.print(f"AssemblyAI v2 transcription outputs written to: {output_dir}")
            console.print(f"Original transcript: {output_dir / 'transcript_original.txt'}")
            return 0

        if args.command == "translate":
            output_dir = run_translation(
                store=store,
                session_id=session_id,
                api_key=api_key,
                target_language=args.target_language,
                formal=args.formal,
                console=console,
            )
            console.print(f"AssemblyAI v2 translation outputs written to: {output_dir}")
            console.print(f"English transcript: {output_dir / 'transcript_english.txt'}")
            console.print(f"Bilingual transcript: {output_dir / 'transcript_bilingual.txt'}")
            return 0

        transcription_dir = run_transcription(
            store=store,
            session_id=session_id,
            api_key=api_key,
            poll_seconds=args.poll_seconds,
            console=console,
        )
        console.print(f"AssemblyAI v2 transcription outputs written to: {transcription_dir}")
        translation_dir = run_translation(
            store=store,
            session_id=session_id,
            api_key=api_key,
            target_language=args.target_language,
            formal=args.formal,
            console=console,
        )
        console.print(f"AssemblyAI v2 translation outputs written to: {translation_dir}")
        console.print(f"Original transcript: {translation_dir / 'transcript_original.txt'}")
        console.print(f"English transcript: {translation_dir / 'transcript_english.txt'}")
        console.print(f"Bilingual transcript: {translation_dir / 'transcript_bilingual.txt'}")
        return 0
    except SetupError as exc:
        console.print(f"Setup error: {exc}")
        return 2
    except Exception as exc:  # noqa: BLE001
        console.print(f"AssemblyAI v2 workflow failed: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
