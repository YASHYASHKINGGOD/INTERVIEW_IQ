from __future__ import annotations

import argparse
from pathlib import Path

from app.config import load_settings
from app.console import Console
from app.environment import SetupError, ensure_macos, ensure_supported_python
from app.session_store import SessionStore
from app.transcription import choose_dominant_mono_channel, inspect_wav_channel_levels, process_session_transcription


def latest_session_id(store: SessionStore) -> str:
    session_ids = sorted(
        path.name
        for path in store.base_dir.iterdir()
        if path.is_dir() and (path / "session.json").exists()
    )
    if not session_ids:
        raise FileNotFoundError(f"No sessions found under {store.base_dir}")
    return session_ids[-1]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Debug-transcribe an existing recorded session.")
    parser.add_argument("--session", help="Session id to process. Defaults to the latest session.")
    parser.add_argument("--project-root", default=".", help="Project root containing .env and sessions/")
    parser.add_argument(
        "--with-diarization",
        action="store_true",
        help="Enable pyannote diarization if HF_TOKEN is configured. Omit this to focus on plain transcript output.",
    )
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    project_root = Path(args.project_root).resolve()
    settings = load_settings(project_root)
    console = Console(use_rich=True)

    try:
        ensure_macos()
        ensure_supported_python()
        store = SessionStore(settings.sessions_dir)
        session_id = args.session or latest_session_id(store)
        session = store.load(session_id)
        if not args.with_diarization:
            settings.hf_token = None

        console.print(f"Using session {session.session_id}")
        for chunk in session.chunks:
            raw_path = session.root_dir / chunk.relative_path
            levels = inspect_wav_channel_levels(raw_path)
            dominant_channel = choose_dominant_mono_channel(raw_path)
            formatted_levels = ", ".join(f"ch{index + 1}={level:.2f}" for index, level in enumerate(levels))
            console.print(f"  {chunk.filename}: {formatted_levels or 'no audio levels detected'}")
            if dominant_channel is not None:
                console.print(f"    dominant_mono_channel=ch{dominant_channel + 1}")

        updated = process_session_transcription(
            store=store,
            session_id=session.session_id,
            settings=settings,
            console=console,
        )
        transcript_path = updated.transcript_dir / "transcript.txt"
        preview = transcript_path.read_text(encoding="utf-8").strip()
        console.print("")
        console.print(f"Transcript artifact: {transcript_path}")
        if preview:
            preview_lines = "\n".join(preview.splitlines()[:20])
            console.print("Transcript preview:")
            console.print(preview_lines)
        else:
            console.print("Transcript preview is empty.")
        return 0
    except SetupError as exc:
        console.print(f"Setup error: {exc}")
        return 2
    except Exception as exc:  # noqa: BLE001
        console.print(f"Unhandled error: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
