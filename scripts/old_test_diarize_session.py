from __future__ import annotations

import argparse
import json
from pathlib import Path

from app.config import load_settings
from app.console import Console
from app.environment import SetupError, ensure_macos, ensure_supported_python
from app.session_store import SessionStore
from app.transcription import process_session_diarization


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
    parser = argparse.ArgumentParser(description="Run diarization only on an existing transcript.")
    parser.add_argument("--session", help="Session id to process. Defaults to the latest session.")
    parser.add_argument("--project-root", default=".", help="Project root containing .env and sessions/")
    return parser


def read_transcript_preview(path: Path) -> str:
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8").strip()


def read_speaker_summary(path: Path) -> tuple[list[str], str | None]:
    if not path.exists():
        return [], None
    payload = json.loads(path.read_text(encoding="utf-8"))
    speakers = payload.get("speakers", [])
    transcription = payload.get("transcription", {})
    if not isinstance(speakers, list):
        speakers = []
    diarization_error = None
    if isinstance(transcription, dict):
        value = transcription.get("diarization_error")
        diarization_error = None if value is None else str(value)
    return [str(speaker) for speaker in speakers], diarization_error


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

        transcript_json_path = session.transcript_dir / "transcript.json"
        transcript_txt_path = session.transcript_dir / "transcript.txt"
        before_speakers, before_error = read_speaker_summary(transcript_json_path)
        before_preview = read_transcript_preview(transcript_txt_path)

        console.print(f"Using session {session.session_id}")
        console.print(f"Transcript before diarization: speakers={before_speakers or ['UNKNOWN']}")
        if before_error:
            console.print(f"Previous diarization error: {before_error}")

        updated = process_session_diarization(
            store=store,
            session_id=session.session_id,
            settings=settings,
            console=console,
        )

        after_speakers, after_error = read_speaker_summary(updated.transcript_dir / "transcript.json")
        after_preview = read_transcript_preview(updated.transcript_dir / "transcript.txt")
        console.print("")
        console.print(f"Transcript artifact: {updated.transcript_dir / 'transcript.txt'}")
        console.print(f"Speakers after diarization: {after_speakers or ['UNKNOWN']}")
        if after_error:
            console.print(f"Diarization warning: {after_error}")
        if after_preview:
            preview_lines = "\n".join(after_preview.splitlines()[:20])
            console.print("Transcript preview:")
            console.print(preview_lines)
        elif before_preview:
            console.print("Transcript text still exists but preview is empty after diarization.")
        else:
            console.print("Transcript preview is empty.")
        return 0
    except SetupError as exc:
        console.print(f"Setup error: {exc}")
        return 2
    except RuntimeError as exc:
        console.print(f"Diarization failed: {exc}")
        return 1
    except Exception as exc:  # noqa: BLE001
        console.print(f"Unhandled error: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
