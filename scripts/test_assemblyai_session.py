from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path
from urllib import error, request

from app.console import Console
from app.environment import SetupError, ensure_macos, ensure_supported_python
from app.session_store import SessionStore
from app.utils import ensure_directory, format_seconds, write_json


ASSEMBLYAI_BASE_URL = "https://api.assemblyai.com/v2"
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
    parser = argparse.ArgumentParser(
        description="Upload an existing session audio file to AssemblyAI for speaker-labeled English translation."
    )
    parser.add_argument("--session", help="Session id to process. Defaults to the latest session.")
    parser.add_argument("--project-root", default=".", help="Project root containing .env and sessions/")
    parser.add_argument("--api-key", help="AssemblyAI API key. Falls back to ASSEMBLYAI_API_KEY env var.")
    parser.add_argument(
        "--poll-seconds",
        type=int,
        default=5,
        help="Polling interval while waiting for AssemblyAI to finish.",
    )
    return parser


def load_dotenv(path: Path) -> None:
    if not path.exists():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


def resolve_api_key(project_root: Path, provided_key: str | None) -> str:
    load_dotenv(project_root / ".env")
    api_key = provided_key or os.getenv("ASSEMBLYAI_API_KEY")
    if not api_key:
        raise SetupError("AssemblyAI API key not configured. Pass --api-key or set ASSEMBLYAI_API_KEY in .env.")
    return api_key


def http_json(
    *,
    method: str,
    url: str,
    api_key: str,
    payload: dict[str, object] | None = None,
) -> dict[str, object]:
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    req = request.Request(
        url,
        method=method,
        data=data,
        headers={
            "Authorization": api_key,
            "Content-Type": "application/json",
        },
    )
    try:
        with request.urlopen(req) as response:
            return json.loads(response.read().decode("utf-8"))
    except error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"AssemblyAI request failed ({exc.code}): {body}") from exc


def upload_audio(audio_path: Path, *, api_key: str, console: Console) -> str:
    console.print(f"Uploading audio: {audio_path.name}")
    audio_bytes = audio_path.read_bytes()
    req = request.Request(
        f"{ASSEMBLYAI_BASE_URL}/upload",
        method="POST",
        data=audio_bytes,
        headers={"Authorization": api_key, "Content-Type": "application/octet-stream"},
    )
    try:
        with request.urlopen(req) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"AssemblyAI upload failed ({exc.code}): {body}") from exc
    upload_url = payload.get("upload_url")
    if not upload_url:
        raise RuntimeError("AssemblyAI upload did not return an upload_url.")
    return str(upload_url)


def submit_transcript_job(upload_url: str, *, api_key: str, console: Console) -> str:
    console.print("Submitting AssemblyAI transcript job")
    payload = {
        "audio_url": upload_url,
        "speaker_labels": True,
        "language_detection": True,
        "speech_models": ["universal-3-pro", "universal-2"],
        "speech_understanding": {
            "request": {
                "translation": {
                    "target_languages": ["en"],
                    "match_original_utterance": True,
                }
            }
        },
    }
    response = http_json(
        method="POST",
        url=f"{ASSEMBLYAI_BASE_URL}/transcript",
        api_key=api_key,
        payload=payload,
    )
    transcript_id = response.get("id")
    if not transcript_id:
        raise RuntimeError(f"AssemblyAI transcript request did not return an id: {response}")
    return str(transcript_id)


def poll_transcript_job(transcript_id: str, *, api_key: str, poll_seconds: int, console: Console) -> dict[str, object]:
    url = f"{ASSEMBLYAI_BASE_URL}/transcript/{transcript_id}"
    while True:
        payload = http_json(method="GET", url=url, api_key=api_key)
        status = str(payload.get("status", "unknown"))
        console.print(f"AssemblyAI status: {status}")
        if status == "completed":
            return payload
        if status == "error":
            raise RuntimeError(f"AssemblyAI transcription failed: {payload.get('error')}")
        time.sleep(max(poll_seconds, 1))


def format_utterance_line(utterance: dict[str, object], *, use_translation: bool) -> str:
    start_seconds = float(utterance.get("start", 0)) / 1000.0
    end_seconds = float(utterance.get("end", 0)) / 1000.0
    speaker = str(utterance.get("speaker") or "UNKNOWN")
    text = str(utterance.get("text") or "").strip()
    if use_translation:
        translated_texts = utterance.get("translated_texts", {})
        if isinstance(translated_texts, dict):
            translated_en = translated_texts.get("en")
            if translated_en:
                text = str(translated_en).strip()
    return f"[{format_seconds(start_seconds)} - {format_seconds(end_seconds)}] {speaker}: {text}"


def write_outputs(session_root: Path, payload: dict[str, object]) -> Path:
    output_dir = ensure_directory(session_root / "assemblyai")
    utterances = payload.get("utterances", [])
    if not isinstance(utterances, list):
        utterances = []

    write_json(output_dir / "response.json", payload)

    original_lines = [format_utterance_line(item, use_translation=False) for item in utterances if isinstance(item, dict)]
    english_lines = [format_utterance_line(item, use_translation=True) for item in utterances if isinstance(item, dict)]
    bilingual_lines = []
    for item in utterances:
        if not isinstance(item, dict):
            continue
        original_line = format_utterance_line(item, use_translation=False)
        translated_line = format_utterance_line(item, use_translation=True)
        bilingual_lines.append(original_line)
        if translated_line != original_line:
            bilingual_lines.append(f"  EN: {translated_line.split(': ', 1)[1] if ': ' in translated_line else translated_line}")

    (output_dir / "transcript_original.txt").write_text("\n".join(original_lines) + ("\n" if original_lines else ""), encoding="utf-8")
    (output_dir / "transcript_english.txt").write_text("\n".join(english_lines) + ("\n" if english_lines else ""), encoding="utf-8")
    (output_dir / "transcript_bilingual.txt").write_text("\n".join(bilingual_lines) + ("\n" if bilingual_lines else ""), encoding="utf-8")

    with (output_dir / "utterances.jsonl").open("w", encoding="utf-8") as handle:
        for item in utterances:
            if isinstance(item, dict):
                handle.write(json.dumps(item, ensure_ascii=False) + "\n")

    summary = {
        "id": payload.get("id"),
        "status": payload.get("status"),
        "language_code": payload.get("language_code"),
        "language_detection_results": payload.get("language_detection_results"),
        "speakers": sorted({str(item.get("speaker")) for item in utterances if isinstance(item, dict) and item.get("speaker")}),
        "utterance_count": len(utterances),
        "text": payload.get("text"),
        "translated_texts": payload.get("translated_texts"),
    }
    write_json(output_dir / "summary.json", summary)
    return output_dir


def resolve_audio_path(session_root: Path) -> Path:
    preferred = session_root / "transcript" / "normalized" / "session_audio.wav"
    if preferred.exists():
        return preferred
    raise FileNotFoundError(
        f"Expected normalized session audio at '{preferred}'. Run local transcription first so session_audio.wav exists."
    )


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    project_root = Path(args.project_root).resolve()
    console = Console(use_rich=True)

    try:
        ensure_macos()
        ensure_supported_python()
        api_key = resolve_api_key(project_root, args.api_key)
        store = SessionStore(project_root / "sessions")
        session_id = args.session or latest_session_id(store)
        session = store.load(session_id)
        audio_path = resolve_audio_path(session.root_dir)

        upload_url = upload_audio(audio_path, api_key=api_key, console=console)
        transcript_id = submit_transcript_job(upload_url, api_key=api_key, console=console)
        console.print(f"AssemblyAI transcript id: {transcript_id}")
        payload = poll_transcript_job(
            transcript_id,
            api_key=api_key,
            poll_seconds=args.poll_seconds,
            console=console,
        )
        output_dir = write_outputs(session.root_dir, payload)
        console.print(f"AssemblyAI outputs written to: {output_dir}")
        english_path = output_dir / "transcript_english.txt"
        preview = english_path.read_text(encoding="utf-8").strip()
        if preview:
            console.print("English transcript preview:")
            console.print("\n".join(preview.splitlines()[:20]))
        return 0
    except SetupError as exc:
        console.print(f"Setup error: {exc}")
        return 2
    except Exception as exc:  # noqa: BLE001
        console.print(f"AssemblyAI test failed: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
