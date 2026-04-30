from __future__ import annotations

import argparse
from pathlib import Path

from app.config import load_settings
from app.console import Console
from app.environment import SetupError, ensure_macos, ensure_supported_python
from app.recording import inspect_devices, record_session
from app.session_store import SessionStore
from app.transcription import process_session_transcription
from app.ui import start_ui_server


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Interview transcript builder")
    subparsers = parser.add_subparsers(dest="command", required=True)

    inspect_parser = subparsers.add_parser("inspect-devices", help="List available input devices")
    inspect_parser.add_argument("--project-root", default=".", help="Project root containing .env and sessions/")

    record_parser = subparsers.add_parser("record", help="Record interview audio into chunked WAV files")
    record_parser.add_argument("--session-name", required=True, help="Human-readable session name")
    record_parser.add_argument("--device", help="Input device index or substring match")
    record_parser.add_argument("--chunk-seconds", type=int, help="Chunk size in seconds")
    record_parser.add_argument("--sample-rate", type=int, help="Override the device sample rate")
    record_parser.add_argument("--channels", type=int, help="Override recorded input channels")
    record_parser.add_argument("--project-root", default=".", help="Project root containing .env and sessions/")

    transcribe_parser = subparsers.add_parser("transcribe", help="Transcribe and diarize a recorded session")
    transcribe_parser.add_argument("--session", required=True, help="Session id to process")
    transcribe_parser.add_argument("--project-root", default=".", help="Project root containing .env and sessions/")

    ui_parser = subparsers.add_parser("ui", help="Launch the local workflow UI")
    ui_parser.add_argument("--host", default="127.0.0.1", help="Host interface for the local UI server")
    ui_parser.add_argument("--port", type=int, default=8765, help="Port for the local UI server")
    ui_parser.add_argument("--project-root", default=".", help="Project root containing .env and sessions/")
    return parser


def run(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    project_root = Path(args.project_root).resolve()
    settings = load_settings(project_root)
    console = Console(use_rich=True)

    try:
        ensure_macos()
        ensure_supported_python()
        store = SessionStore(settings.sessions_dir)
        if args.command == "inspect-devices":
            inspect_devices(console)
            return 0
        if args.command == "record":
            chunk_seconds = args.chunk_seconds or settings.chunk_seconds
            record_session(
                store=store,
                session_name=args.session_name,
                device_query=args.device or settings.default_device,
                chunk_seconds=chunk_seconds,
                sample_rate=args.sample_rate,
                channels=args.channels,
                console=console,
            )
            return 0
        if args.command == "transcribe":
            process_session_transcription(
                store=store,
                session_id=args.session,
                settings=settings,
                console=console,
            )
            return 0
        if args.command == "ui":
            start_ui_server(
                settings=settings,
                store=store,
                host=args.host,
                port=args.port,
            )
            return 0
    except SetupError as exc:
        console.print(f"Setup error: {exc}")
        return 2
    except FileNotFoundError as exc:
        console.print(str(exc))
        return 1
    except KeyboardInterrupt:
        console.print("Interrupted.")
        return 130
    except Exception as exc:  # noqa: BLE001
        console.print(f"Unhandled error: {exc}")
        return 1

    parser.print_help()
    return 1


def main() -> int:
    return run()
