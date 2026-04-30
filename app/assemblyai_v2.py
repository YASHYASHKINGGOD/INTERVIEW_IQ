from __future__ import annotations

import json
import os
import time
from pathlib import Path
from urllib import error, request

from app.console import Console

class SetupError(RuntimeError):
    pass

from app.session_store import SessionStore
from app.utils import ensure_directory, format_seconds, write_json


ASSEMBLYAI_BASE_URL = "https://api.assemblyai.com/v2"
ASSEMBLYAI_UNDERSTANDING_URL = "https://llm-gateway.assemblyai.com/v1/understanding"
ASSEMBLYAI_V2_DIRNAME = "assemblyai_v2"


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


def latest_session_id(store: SessionStore) -> str:
    session_ids = sorted(
        path.name
        for path in store.base_dir.iterdir()
        if path.is_dir() and (path / "session.json").exists()
    )
    if not session_ids:
        raise FileNotFoundError(f"No sessions found under {store.base_dir}")
    return session_ids[-1]


def resolve_audio_path(session_root: Path) -> Path:
    preferred = session_root / "transcript" / "normalized" / "session_audio.wav"
    if preferred.exists():
        return preferred
    raise FileNotFoundError(
        f"Expected normalized session audio at '{preferred}'. Run local transcription first so session_audio.wav exists."
    )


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
    req = request.Request(
        f"{ASSEMBLYAI_BASE_URL}/upload",
        method="POST",
        data=audio_path.read_bytes(),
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


def submit_transcription_job(
    upload_url: str,
    *,
    api_key: str,
    console: Console,
    stereo: bool = False,
) -> str:
    """
    Submit a transcription job to AssemblyAI.

    stereo=True  → multichannel mode: channel 0 = mic (candidate), channel 1 = system audio (interviewer).
                   Speaker labels are determined by channel — no heuristic needed.
    stereo=False → standard speaker_labels diarization for mono mic-only recordings.
    """
    if stereo:
        console.print("Submitting AssemblyAI v2 transcription job (multichannel — L=mic, R=system audio)")
        payload: dict[str, object] = {
            "audio_url": upload_url,
            "multichannel": True,
            "language_detection": True,
            "speech_models": ["universal-2", "universal"],
        }
    else:
        console.print("Submitting AssemblyAI v2 transcription job (mono, speaker diarization)")
        payload = {
            "audio_url": upload_url,
            "speaker_labels": True,
            "language_detection": True,
            "speech_models": ["universal-2", "universal"],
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


def poll_transcription_job(
    transcript_id: str,
    *,
    api_key: str,
    poll_seconds: int,
    console: Console,
) -> dict[str, object]:
    url = f"{ASSEMBLYAI_BASE_URL}/transcript/{transcript_id}"
    while True:
        payload = http_json(method="GET", url=url, api_key=api_key)
        status = str(payload.get("status", "unknown"))
        console.print(f"AssemblyAI v2 transcription status: {status}")
        if status == "completed":
            return payload
        if status == "error":
            raise RuntimeError(f"AssemblyAI transcription failed: {payload.get('error')}")
        time.sleep(max(poll_seconds, 1))


def submit_translation_job(
    transcript_id: str,
    *,
    api_key: str,
    target_language: str,
    formal: bool,
    match_original_utterance: bool,
    console: Console,
) -> dict[str, object]:
    console.print(f"Submitting AssemblyAI v2 translation job for '{target_language}'")
    payload = {
        "transcript_id": transcript_id,
        "speech_understanding": {
            "request": {
                "translation": {
                    "target_languages": [target_language],
                    "formal": formal,
                    "match_original_utterance": match_original_utterance,
                }
            }
        },
    }
    response = http_json(
        method="POST",
        url=ASSEMBLYAI_UNDERSTANDING_URL,
        api_key=api_key,
        payload=payload,
    )
    translation_status = (
        response.get("speech_understanding", {})
        .get("response", {})
        .get("translation", {})
        .get("status")
    )
    if translation_status and translation_status != "success":
        raise RuntimeError(f"AssemblyAI translation did not complete successfully: {translation_status}")
    return response


def format_utterance_line(utterance: dict[str, object], *, translated_language: str | None = None) -> str:
    start_seconds = float(utterance.get("start", 0)) / 1000.0
    end_seconds = float(utterance.get("end", 0)) / 1000.0
    speaker = str(utterance.get("speaker") or "UNKNOWN")
    text = str(utterance.get("text") or "").strip()
    if translated_language:
        translated_texts = utterance.get("translated_texts", {})
        if isinstance(translated_texts, dict):
            translated_text = translated_texts.get(translated_language)
            if translated_text:
                text = str(translated_text).strip()
    return f"[{format_seconds(start_seconds)} - {format_seconds(end_seconds)}] {speaker}: {text}"


def _output_dir(session_root: Path) -> Path:
    return ensure_directory(session_root / ASSEMBLYAI_V2_DIRNAME)


def write_transcription_outputs(session_root: Path, payload: dict[str, object]) -> Path:
    output_dir = _output_dir(session_root)
    utterances = payload.get("utterances", [])
    if not isinstance(utterances, list):
        utterances = []

    write_json(output_dir / "response_original.json", payload)
    original_lines = [format_utterance_line(item) for item in utterances if isinstance(item, dict)]
    (output_dir / "transcript_original.txt").write_text(
        "\n".join(original_lines) + ("\n" if original_lines else ""),
        encoding="utf-8",
    )
    with (output_dir / "utterances_original.jsonl").open("w", encoding="utf-8") as handle:
        for item in utterances:
            if isinstance(item, dict):
                handle.write(json.dumps(item, ensure_ascii=False) + "\n")

    summary = {
        "transcript_id": payload.get("id"),
        "transcription_status": payload.get("status"),
        "language_code": payload.get("language_code"),
        "language_detection_results": payload.get("language_detection_results"),
        "speakers": sorted({str(item.get("speaker")) for item in utterances if isinstance(item, dict) and item.get("speaker")}),
        "utterance_count": len(utterances),
        "text": payload.get("text"),
        "translation_languages": [],
    }
    write_json(output_dir / "summary.json", summary)
    return output_dir


def _merge_bilingual_lines(
    original_utterances: list[dict[str, object]],
    translated_utterances: list[dict[str, object]],
    *,
    target_language: str,
) -> list[str]:
    lines: list[str] = []
    for index, original in enumerate(original_utterances):
        if not isinstance(original, dict):
            continue
        lines.append(format_utterance_line(original))
        translated = translated_utterances[index] if index < len(translated_utterances) else {}
        if not isinstance(translated, dict):
            translated = {}
        translated_line = format_utterance_line(translated or original, translated_language=target_language)
        translated_text = translated_line.split(": ", 1)[1] if ": " in translated_line else translated_line
        lines.append(f"  EN: {translated_text}")
    return lines


def write_translation_outputs(
    session_root: Path,
    *,
    original_payload: dict[str, object],
    translation_payload: dict[str, object],
    target_language: str,
) -> Path:
    output_dir = _output_dir(session_root)
    original_utterances = original_payload.get("utterances", [])
    translated_utterances = translation_payload.get("utterances", [])
    if not isinstance(original_utterances, list):
        original_utterances = []
    if not isinstance(translated_utterances, list):
        translated_utterances = []

    write_json(output_dir / f"response_translation_{target_language}.json", translation_payload)

    translated_lines = [
        format_utterance_line(item, translated_language=target_language)
        for item in translated_utterances
        if isinstance(item, dict)
    ]
    bilingual_lines = _merge_bilingual_lines(
        [item for item in original_utterances if isinstance(item, dict)],
        [item for item in translated_utterances if isinstance(item, dict)],
        target_language=target_language,
    )
    (output_dir / "transcript_english.txt").write_text(
        "\n".join(translated_lines) + ("\n" if translated_lines else ""),
        encoding="utf-8",
    )
    (output_dir / "transcript_bilingual.txt").write_text(
        "\n".join(bilingual_lines) + ("\n" if bilingual_lines else ""),
        encoding="utf-8",
    )
    with (output_dir / f"utterances_translation_{target_language}.jsonl").open("w", encoding="utf-8") as handle:
        for item in translated_utterances:
            if isinstance(item, dict):
                handle.write(json.dumps(item, ensure_ascii=False) + "\n")

    summary_path = output_dir / "summary.json"
    summary = json.loads(summary_path.read_text(encoding="utf-8")) if summary_path.exists() else {}
    languages = list(summary.get("translation_languages", []))
    if target_language not in languages:
        languages.append(target_language)
    summary.update(
        {
            "translation_languages": sorted(languages),
            "translated_texts": translation_payload.get("translated_texts", {}),
            "translation_status": (
                translation_payload.get("speech_understanding", {})
                .get("response", {})
                .get("translation", {})
                .get("status")
            ),
        }
    )
    write_json(summary_path, summary)
    return output_dir


def load_original_payload(session_root: Path) -> dict[str, object]:
    path = _output_dir(session_root) / "response_original.json"
    if not path.exists():
        raise FileNotFoundError(
            f"Missing original AssemblyAI v2 response at '{path}'. Run the v2 transcribe step first."
        )
    return json.loads(path.read_text(encoding="utf-8"))


def run_transcription(
    *,
    store: SessionStore,
    session_id: str,
    api_key: str,
    poll_seconds: int,
    console: Console,
) -> Path:
    session = store.load(session_id)
    audio_path = resolve_audio_path(session.root_dir)
    upload_url = upload_audio(audio_path, api_key=api_key, console=console)
    transcript_id = submit_transcription_job(upload_url, api_key=api_key, console=console)
    console.print(f"AssemblyAI v2 transcript id: {transcript_id}")
    payload = poll_transcription_job(
        transcript_id,
        api_key=api_key,
        poll_seconds=poll_seconds,
        console=console,
    )
    return write_transcription_outputs(session.root_dir, payload)


def run_translation(
    *,
    store: SessionStore,
    session_id: str,
    api_key: str,
    target_language: str,
    formal: bool,
    console: Console,
) -> Path:
    session = store.load(session_id)
    original_payload = load_original_payload(session.root_dir)
    transcript_id = original_payload.get("id")
    if not transcript_id:
        raise RuntimeError("Existing AssemblyAI v2 original response is missing the transcript id.")
    translation_payload = submit_translation_job(
        str(transcript_id),
        api_key=api_key,
        target_language=target_language,
        formal=formal,
        match_original_utterance=True,
        console=console,
    )
    return write_translation_outputs(
        session.root_dir,
        original_payload=original_payload,
        translation_payload=translation_payload,
        target_language=target_language,
    )
