"""
InterviewIQ — FastAPI backend server.

Spawned by Electron as a child process. Listens on localhost:37421.
All endpoints are prefixed /api/.

Endpoints
---------
GET   /api/health
GET   /api/sessions
POST  /api/recording/start          body: StartRecordingRequest
POST  /api/recording/stop
POST  /api/process/{session_id}     body: ProcessRequest  (via AssemblyAI)
POST  /api/process/{session_id}/from-transcript  body: FromTranscriptRequest
GET   /api/process/{session_id}/status
POST  /api/process/{session_id}/speaker-map  body: SpeakerMapRequest
GET   /api/report/{session_id}
PATCH /api/sessions/{session_id}/context   body: UpdateContextRequest
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import threading
from pathlib import Path
from typing import Any

import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from app.config import load_settings
from app.session_store import SessionStore

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("interviewiq.server")

# ---------------------------------------------------------------------------
# Global state
# ---------------------------------------------------------------------------

PROJECT_ROOT = Path(__file__).parent.parent
settings = load_settings(PROJECT_ROOT)
store = SessionStore(settings.sessions_dir)

# Recording state — only one active recording at a time
_recording_thread: threading.Thread | None = None
_recording_stop_event: threading.Event = threading.Event()
_recording_pause_event: threading.Event = threading.Event()
_active_session_id: str | None = None

# Swift capturer subprocess (ScreenCaptureKit — system audio + mic, macOS 13+)
_capturer_proc: Any | None = None  # subprocess.Popen

# Processing jobs: session_id → {stage, progress, error, report}
_jobs: dict[str, dict[str, Any]] = {}

app = FastAPI(title="InterviewIQ", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Request / response models
# ---------------------------------------------------------------------------

class StartRecordingRequest(BaseModel):
    session_name: str = "interview"
    role: str = ""
    company: str = ""
    seniority: str = ""
    jd_text: str = ""
    resume_text: str = ""
    device: str | None = None          # sounddevice mic input device name/index
    meeting_app: str | None = None     # app to target for system audio (e.g. "Google Chrome")


class ProcessRequest(BaseModel):
    assemblyai_api_key: str | None = None
    speaker_map: dict[str, str] | None = None   # e.g. {"A": "candidate", "B": "interviewer"}
    role: str = ""
    company: str = ""
    jd_text: str = ""
    resume_text: str = ""


class SpeakerMapRequest(BaseModel):
    speaker_map: dict[str, str]   # {"A": "candidate", "B": "interviewer"}


class FromTranscriptRequest(BaseModel):
    """Process a session from an existing text transcript file (no AssemblyAI needed)."""
    transcript_filename: str = "transcript_english_dummy.txt"
    candidate_speaker: str = "A"   # which speaker letter is the candidate
    role: str = ""
    company: str = ""
    jd_text: str = ""
    resume_text: str = ""


class UpdateContextRequest(BaseModel):
    role: str | None = None
    company: str | None = None
    seniority: str | None = None
    jd_text: str | None = None
    resume_text: str | None = None


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _is_stereo(audio_path: Path) -> bool:
    """Return True if the WAV file has 2 channels (stereo = Swift capturer output)."""
    import wave as _wave
    try:
        with _wave.open(str(audio_path), "rb") as wf:
            return wf.getnchannels() == 2
    except Exception:
        return False


def _capturer_binary() -> Path | None:
    """Find the compiled Swift capturer binary (ScreenCaptureKit helper)."""
    # Look next to this file, in the project root, or bundled inside Electron
    candidates = [
        PROJECT_ROOT / "capturer" / "capturer",
        Path(__file__).parent.parent / "capturer" / "capturer",
        # Electron packaged path: resources/capturer
        Path(__file__).parent.parent.parent / "resources" / "capturer",
    ]
    for p in candidates:
        if p.exists() and p.is_file():
            return p
    return None


def _report_path(session_id: str) -> Path:
    return settings.sessions_dir / session_id / "interviewiq_report.json"


def _context_path(session_id: str) -> Path:
    return settings.sessions_dir / session_id / "interviewiq_context.json"


def _save_context(session_id: str, ctx: dict[str, Any]) -> None:
    _context_path(session_id).write_text(json.dumps(ctx, indent=2), encoding="utf-8")


def _load_context(session_id: str) -> dict[str, Any]:
    p = _context_path(session_id)
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    return {}


def _speakers_path(session_id: str) -> Path:
    return settings.sessions_dir / session_id / "assemblyai_v2" / "response_original.json"


def _speakers_detected(session_id: str) -> list[str]:
    """Return sorted speaker labels from the AssemblyAI response if transcription is done."""
    p = _speakers_path(session_id)
    if not p.exists():
        return []
    data = json.loads(p.read_text(encoding="utf-8"))
    utterances = data.get("utterances") or []
    return sorted({str(u.get("speaker", "")) for u in utterances if u.get("speaker")})


def _resolve_audio_path(session_id: str) -> Path:
    """
    Find the best available audio file for processing.

    Priority:
    1. screencapture.wav — stereo WAV from Swift ScreenCaptureKit capturer
       (L=mic/candidate, R=system audio/interviewer — best for diarization)
    2. session_audio.wav — concatenated + normalised mic chunks (legacy)
    3. First raw mic chunk (last resort)
    """
    session_root = settings.sessions_dir / session_id
    raw_dir = session_root / "raw"

    # 1. Swift capturer stereo WAV (system audio + mic)
    capturer_wav = raw_dir / "screencapture.wav"
    if capturer_wav.exists() and capturer_wav.stat().st_size > 44:  # more than just a WAV header
        logger.info("Using Swift capturer WAV: %s", capturer_wav)
        return capturer_wav

    # 2. Concatenated normalised audio
    preferred = session_root / "transcript" / "normalized" / "session_audio.wav"
    if preferred.exists():
        return preferred

    # 3. First raw sounddevice chunk
    chunks = sorted(raw_dir.glob("chunk_*.wav")) if raw_dir.exists() else []
    if chunks:
        return chunks[0]

    raise FileNotFoundError(f"No audio found for session {session_id}")


def _session_to_summary(session_id: str) -> dict[str, Any]:
    """Build a compact session summary for the sessions list."""
    try:
        session = store.load(session_id)
    except Exception:
        return {}

    report: dict[str, Any] | None = None
    rp = _report_path(session_id)
    if rp.exists():
        try:
            report = json.loads(rp.read_text(encoding="utf-8"))
        except Exception:
            pass

    ctx = _load_context(session_id)
    duration = 0
    if session.chunks:
        last = session.chunks[-1]
        duration = int(last.end_seconds)

    # Detect any text transcript file in assemblyai_v2/
    aai_dir = settings.sessions_dir / session_id / "assemblyai_v2"
    text_transcripts = sorted(aai_dir.glob("transcript_*.txt")) if aai_dir.exists() else []
    text_transcript_filename = text_transcripts[0].name if text_transcripts else None

    return {
        "session_id": session_id,
        "session_name": session.session_name,
        "role": ctx.get("role", ""),
        "company": ctx.get("company", ""),
        "date": session.created_at.strftime("%b %d, %Y"),
        "created_at": session.created_at.isoformat(),
        "status": session.status,
        "duration_seconds": duration,
        "chunk_count": session.chunk_counter,
        "has_report": report is not None,
        "overall_score": report["overall"]["overall_score"] if report else None,
        "question_count": len(report["questions"]) if report else None,
        "has_text_transcript": text_transcript_filename is not None,
        "text_transcript_filename": text_transcript_filename,
    }


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@app.get("/api/health")
def health():
    return {"ok": True, "version": "1.0.0"}


@app.get("/api/sessions")
def list_sessions():
    sessions_dir = settings.sessions_dir
    if not sessions_dir.exists():
        return {"sessions": []}
    session_ids = sorted(
        (p.name for p in sessions_dir.iterdir() if p.is_dir() and (p / "session.json").exists()),
        reverse=True,
    )
    summaries = [s for sid in session_ids if (s := _session_to_summary(sid))]
    return {"sessions": summaries}


PROFILE_PATH = PROJECT_ROOT / "profile.json"

def _load_profile() -> dict:
    if PROFILE_PATH.exists():
        return json.loads(PROFILE_PATH.read_text(encoding="utf-8"))
    return {}

def _save_profile(data: dict) -> None:
    PROFILE_PATH.write_text(json.dumps(data, indent=2), encoding="utf-8")


class ProfileRequest(BaseModel):
    resume_text: str = ""
    name: str = ""


@app.get("/api/profile")
def get_profile():
    return _load_profile()


@app.post("/api/profile")
def save_profile(body: ProfileRequest):
    data = _load_profile()
    data["resume_text"] = body.resume_text
    data["name"] = body.name
    _save_profile(data)
    return {"ok": True, "profile": data}


@app.delete("/api/sessions/{session_id}")
def delete_session(session_id: str):
    """Permanently delete a session and all its files."""
    import shutil
    session_dir = settings.sessions_dir / session_id
    if not session_dir.exists():
        raise HTTPException(404, f"Session {session_id} not found")
    # Safety: only delete directories that have a session.json marker
    if not (session_dir / "session.json").exists():
        raise HTTPException(400, "Not a valid session directory")
    shutil.rmtree(session_dir)
    return {"ok": True, "deleted": session_id}


@app.post("/api/recording/start")
def start_recording(body: StartRecordingRequest):
    global _recording_thread, _recording_stop_event, _recording_pause_event, _active_session_id, _capturer_proc

    if _recording_thread and _recording_thread.is_alive():
        raise HTTPException(400, "A recording is already in progress")

    _recording_stop_event = threading.Event()
    _recording_pause_event = threading.Event()

    from app.console import Console
    from app.recording import record_session

    console = Console()
    captured: dict[str, Any] = {}

    def _on_started(session):  # type: ignore[no-untyped-def]
        captured["session"] = session

    def _run() -> None:
        record_session(
            store=store,
            session_name=body.session_name or "interview",
            device_query=body.device,
            chunk_seconds=settings.chunk_seconds,
            console=console,
            stop_event=_recording_stop_event,
            pause_event=_recording_pause_event,
            on_session_started=_on_started,
        )

    _recording_thread = threading.Thread(target=_run, daemon=True)
    _recording_thread.start()

    # Give recording thread a moment to create the session
    import time
    for _ in range(20):
        if "session" in captured:
            break
        time.sleep(0.1)

    if "session" not in captured:
        _recording_stop_event.set()
        raise HTTPException(500, "Recording failed to start — no audio device found or permission denied")

    session = captured["session"]
    _active_session_id = session.session_id

    # ── Try to launch the Swift ScreenCaptureKit capturer ──────────────────
    # This captures system audio (interviewer) + mic (candidate) into a single
    # stereo WAV. If unavailable (binary not built, macOS < 13), we fall back
    # to the existing sounddevice mic-only recording above.
    capturer_bin = _capturer_binary()
    capturer_output = settings.sessions_dir / session.session_id / "raw" / "screencapture.wav"
    capturer_audio: str | None = None

    if capturer_bin is not None:
        import subprocess
        cmd = [
            str(capturer_bin),
            "--output", str(capturer_output),
        ]
        if body.meeting_app:
            cmd += ["--app", body.meeting_app]
        try:
            _capturer_proc = subprocess.Popen(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,  # capture logs from the Swift helper
            )
            capturer_audio = str(capturer_output)
            logger.info("Swift capturer started (pid=%s) → %s", _capturer_proc.pid, capturer_output)
        except Exception as exc:
            logger.warning("Failed to start Swift capturer: %s", exc)
            _capturer_proc = None
    else:
        logger.info("Swift capturer binary not found — using mic-only (sounddevice)")

    ctx = {
        "role": body.role,
        "company": body.company,
        "seniority": body.seniority,
        "jd_text": body.jd_text,
        "resume_text": body.resume_text,
        "recording_device": session.audio_device,
        "capturer_audio": capturer_audio,  # path to stereo WAV if capturer is running
    }
    _save_context(session.session_id, ctx)

    return {
        "ok": True,
        "session_id": session.session_id,
        "session_name": session.session_name,
        "has_system_audio": capturer_audio is not None,
    }


@app.post("/api/recording/stop")
def stop_recording():
    global _recording_stop_event, _active_session_id, _capturer_proc

    if not _active_session_id:
        raise HTTPException(400, "No active recording")

    _recording_stop_event.set()

    # Stop the Swift capturer gracefully (SIGTERM → flushes WAV)
    if _capturer_proc is not None:
        import signal as _signal
        try:
            _capturer_proc.send_signal(_signal.SIGTERM)
            _capturer_proc.wait(timeout=10)  # give it time to write the WAV header
            logger.info("Swift capturer stopped (exit code %s)", _capturer_proc.returncode)
        except Exception as exc:
            logger.warning("Error stopping Swift capturer: %s", exc)
            try:
                _capturer_proc.kill()
            except Exception:
                pass
        _capturer_proc = None

    # Wait briefly for sounddevice thread to finish writing the final chunk
    if _recording_thread:
        _recording_thread.join(timeout=5)

    return {"ok": True, "session_id": _active_session_id}


@app.post("/api/recording/pause")
def pause_recording():
    global _recording_pause_event, _capturer_proc
    if not _active_session_id:
        raise HTTPException(400, "No active recording")
    _recording_pause_event.set()
    if _capturer_proc is not None:
        import signal as _signal
        try:
            _capturer_proc.send_signal(_signal.SIGSTOP)
        except Exception:
            pass
    return {"ok": True, "paused": True}


@app.post("/api/recording/resume")
def resume_recording():
    global _recording_pause_event, _capturer_proc
    if not _active_session_id:
        raise HTTPException(400, "No active recording")
    _recording_pause_event.clear()
    if _capturer_proc is not None:
        import signal as _signal
        try:
            _capturer_proc.send_signal(_signal.SIGCONT)
        except Exception:
            pass
    return {"ok": True, "paused": False}


@app.post("/api/process/{session_id}")
def start_processing(session_id: str, body: ProcessRequest):
    if session_id in _jobs and _jobs[session_id].get("stage") not in (None, "error", "done"):
        raise HTTPException(400, "Processing already in progress")

    ctx = _load_context(session_id)
    role = body.role or ctx.get("role", "")
    company = body.company or ctx.get("company", "")
    jd_text = body.jd_text or ctx.get("jd_text", "")
    resume_text = body.resume_text or ctx.get("resume_text", "")

    api_key = (
        body.assemblyai_api_key
        or os.getenv("ASSEMBLYAI_API_KEY")
        or ""
    )

    _jobs[session_id] = {"stage": "queued", "progress": 0, "error": None, "report": None}

    def _run() -> None:
        try:
            _run_processing(
                session_id=session_id,
                api_key=api_key,
                speaker_map=body.speaker_map,
                role=role,
                company=company,
                jd_text=jd_text,
                resume_text=resume_text,
            )
        except Exception as exc:
            logger.exception("Processing failed for session %s", session_id)
            _jobs[session_id]["stage"] = "error"
            _jobs[session_id]["error"] = str(exc)

    t = threading.Thread(target=_run, daemon=True)
    t.start()
    return {"ok": True, "session_id": session_id}


def _run_processing(
    *,
    session_id: str,
    api_key: str,
    speaker_map: dict[str, str] | None,
    role: str,
    company: str,
    jd_text: str,
    resume_text: str,
) -> None:
    job = _jobs[session_id]
    ctx = _load_context(session_id)

    # ── Stage 1: Upload ───────────────────────────────────────────────────
    job["stage"] = "uploading"
    job["progress"] = 5

    from app.assemblyai_v2 import (
        upload_audio,
        submit_transcription_job,
        poll_transcription_job,
        write_transcription_outputs,
    )
    from app.console import Console

    console = Console()
    audio_path = _resolve_audio_path(session_id)
    session_root = settings.sessions_dir / session_id

    # Stereo = Swift capturer WAV (L=mic/candidate, R=system/interviewer)
    # Use multichannel mode so AssemblyAI assigns channel 0→Speaker A, channel 1→Speaker B
    is_stereo = _is_stereo(audio_path)

    upload_url = upload_audio(audio_path, api_key=api_key, console=console)
    job["progress"] = 15

    # ── Stage 2: Transcribe ───────────────────────────────────────────────
    job["stage"] = "transcribing"
    transcript_id = submit_transcription_job(
        upload_url, api_key=api_key, console=console, stereo=is_stereo
    )
    payload = poll_transcription_job(
        transcript_id, api_key=api_key, poll_seconds=5, console=console
    )
    write_transcription_outputs(session_root, payload)
    job["progress"] = 40

    # ── Speaker map ───────────────────────────────────────────────────────
    speakers = _speakers_detected(session_id)
    job["speakers"] = speakers

    if not speaker_map:
        if is_stereo:
            # Deterministic: channel 0 (left=mic) → candidate, channel 1 (right=system) → interviewer
            # AssemblyAI multichannel assigns Speaker A to channel 0, Speaker B to channel 1
            speaker_map = {}
            if len(speakers) >= 1:
                speaker_map[speakers[0]] = "candidate"    # A = channel 0 = mic
            if len(speakers) >= 2:
                speaker_map[speakers[1]] = "interviewer"  # B = channel 1 = system audio
            logger.info("Stereo channel-based speaker map: %s", speaker_map)
        elif len(speakers) >= 2:
            # Mono fallback: no reliable channel info — default interviewer=first, candidate=second
            speaker_map = {speakers[0]: "interviewer", speakers[1]: "candidate"}
            logger.info("Mono fallback speaker map: %s", speaker_map)
        elif len(speakers) == 1:
            speaker_map = {speakers[0]: "candidate"}
        else:
            speaker_map = {}

        # Persist so reanalyse uses the same correct map
        ctx["speaker_map"] = speaker_map
        _save_context(session_id, ctx)

    # ── Stage 3: Segment ─────────────────────────────────────────────────
    job["stage"] = "segmenting"
    job["progress"] = 45

    from app.agents.pipeline import run_pipeline, load_utterances_from_response_json

    response_path = session_root / "assemblyai_v2" / "response_original.json"
    utterances = load_utterances_from_response_json(response_path)

    # ── Stage 4-6: Pipeline ───────────────────────────────────────────────
    job["stage"] = "analysing"
    job["progress"] = 50

    report = asyncio.run(
        run_pipeline(
            utterances,
            speaker_map,
            session_id=session_id,
            role=role,
            company=company,
            jd_text=jd_text,
            resume_text=resume_text,
        )
    )

    job["progress"] = 95

    # ── Save report ───────────────────────────────────────────────────────
    _report_path(session_id).write_text(
        json.dumps(report.dict(), indent=2), encoding="utf-8"
    )
    job["stage"] = "done"
    job["progress"] = 100
    job["report"] = report.dict()


@app.get("/api/transcript/{session_id}")
def get_transcript(session_id: str):
    """Return the raw labelled transcript text and detected speakers."""
    aai_dir = settings.sessions_dir / session_id / "assemblyai_v2"
    txt = aai_dir / "transcript_original.txt"
    if not txt.exists():
        raise HTTPException(404, "Transcript not found")
    ctx = _load_context(session_id)
    speaker_map = ctx.get("speaker_map", {})
    lines = []
    for raw_line in txt.read_text(encoding="utf-8").splitlines():
        # Format: [HH:MM:SS - HH:MM:SS] SPEAKER: text
        lines.append(raw_line)
    return {
        "transcript": txt.read_text(encoding="utf-8"),
        "lines": lines,
        "speaker_map": speaker_map,
    }


class ReanalysisRequest(BaseModel):
    candidate_speaker: str   # "A" or "B" — which AssemblyAI speaker is the candidate


@app.post("/api/process/{session_id}/reanalyse")
def reanalyse_with_speaker(session_id: str, body: ReanalysisRequest):
    """Re-run segmentation + analysis using the existing AssemblyAI transcript with a corrected speaker map."""
    if session_id in _jobs and _jobs[session_id].get("stage") not in (None, "error", "done"):
        raise HTTPException(400, "Processing already in progress")

    response_path = settings.sessions_dir / session_id / "assemblyai_v2" / "response_original.json"
    if not response_path.exists():
        raise HTTPException(404, "AssemblyAI response not found — re-transcription required")

    ctx = _load_context(session_id)
    speakers = _speakers_detected(session_id)
    is_stereo = bool(ctx.get("capturer_audio"))

    if is_stereo:
        # Multichannel: AssemblyAI labels channels as "1", "2", etc.
        # Channel 1 = mic (candidate), Channel 2 = system audio (interviewer) — deterministic
        sorted_spk = sorted(speakers)
        speaker_map = {}
        if len(sorted_spk) >= 1:
            speaker_map[sorted_spk[0]] = "candidate"
        if len(sorted_spk) >= 2:
            speaker_map[sorted_spk[1]] = "interviewer"
    else:
        candidate = body.candidate_speaker.upper()
        speaker_map = {spk: ("candidate" if spk == candidate else "interviewer") for spk in speakers}

    ctx["speaker_map"] = speaker_map
    _save_context(session_id, ctx)

    _jobs[session_id] = {"stage": "queued", "progress": 0, "error": None}

    def _run() -> None:
        try:
            job = _jobs[session_id]
            job["stage"] = "segmenting"
            job["progress"] = 10

            from app.agents.pipeline import run_pipeline, load_utterances_from_response_json
            from app.console import Console

            utterances = load_utterances_from_response_json(response_path)

            job["stage"] = "analysing"
            job["progress"] = 30

            report = asyncio.run(
                run_pipeline(
                    utterances,
                    speaker_map,
                    session_id=session_id,
                    role=ctx.get("role", ""),
                    company=ctx.get("company", ""),
                    jd_text=ctx.get("jd_text", ""),
                    resume_text=ctx.get("resume_text", "") or _load_profile().get("resume_text", ""),
                )
            )

            job["progress"] = 95
            _report_path(session_id).write_text(json.dumps(report.dict(), indent=2), encoding="utf-8")
            job["stage"] = "done"
            job["progress"] = 100
            job["report"] = report.dict()
        except Exception as exc:
            logger.exception("Reanalysis failed for session %s", session_id)
            _jobs[session_id]["stage"] = "error"
            _jobs[session_id]["error"] = str(exc)

    threading.Thread(target=_run, daemon=True).start()
    return {"ok": True, "session_id": session_id, "speaker_map": speaker_map}


@app.post("/api/process/{session_id}/speaker-map")
def set_speaker_map(session_id: str, body: SpeakerMapRequest):
    """Called from the speaker labelling UI to set who is candidate/interviewer."""
    ctx = _load_context(session_id)
    ctx["speaker_map"] = body.speaker_map
    _save_context(session_id, ctx)
    return {"ok": True}


@app.get("/api/process/{session_id}/status")
def processing_status(session_id: str):
    job = _jobs.get(session_id)
    if not job:
        # Check if a report already exists (pre-existing session)
        if _report_path(session_id).exists():
            return {"stage": "done", "progress": 100, "error": None, "speakers": []}
        return {"stage": "not_started", "progress": 0, "error": None, "speakers": []}
    return {
        "stage": job.get("stage"),
        "progress": job.get("progress", 0),
        "error": job.get("error"),
        "speakers": job.get("speakers", []),
    }


@app.get("/api/report/{session_id}")
def get_report(session_id: str):
    rp = _report_path(session_id)
    if not rp.exists():
        raise HTTPException(404, f"No report found for session {session_id}")
    data = json.loads(rp.read_text(encoding="utf-8"))
    # Attach context (role/company) so the frontend can display it
    ctx = _load_context(session_id)
    data["_context"] = ctx
    return data


@app.post("/api/process/{session_id}/from-transcript")
def start_processing_from_transcript(session_id: str, body: FromTranscriptRequest):
    """Run the full agent pipeline from an existing text transcript — no AssemblyAI needed."""
    if session_id in _jobs and _jobs[session_id].get("stage") not in (None, "error", "done"):
        raise HTTPException(400, "Processing already in progress")

    transcript_path = (
        settings.sessions_dir / session_id / "assemblyai_v2" / body.transcript_filename
    )
    if not transcript_path.exists():
        raise HTTPException(404, f"Transcript file not found: {transcript_path}")

    # Persist role/company context
    ctx = _load_context(session_id)
    if body.role:
        ctx["role"] = body.role
    if body.company:
        ctx["company"] = body.company
    if body.jd_text:
        ctx["jd_text"] = body.jd_text
    if body.resume_text:
        ctx["resume_text"] = body.resume_text
    _save_context(session_id, ctx)

    # Build speaker_map: candidate_speaker → "candidate", everything else → "interviewer"
    speaker_map = {body.candidate_speaker.upper(): "candidate"}

    _jobs[session_id] = {"stage": "queued", "progress": 0, "error": None}

    def _run() -> None:
        try:
            _run_pipeline_from_text(
                session_id=session_id,
                transcript_path=transcript_path,
                speaker_map=speaker_map,
                role=ctx.get("role", ""),
                company=ctx.get("company", ""),
                jd_text=ctx.get("jd_text", ""),
                resume_text=ctx.get("resume_text", ""),
            )
        except Exception as exc:
            logger.exception("from-transcript pipeline failed for %s", session_id)
            _jobs[session_id]["stage"] = "error"
            _jobs[session_id]["error"] = str(exc)

    threading.Thread(target=_run, daemon=True).start()
    return {"ok": True, "session_id": session_id}


def _run_pipeline_from_text(
    *,
    session_id: str,
    transcript_path: Path,
    speaker_map: dict[str, str],
    role: str,
    company: str,
    jd_text: str,
    resume_text: str,
) -> None:
    job = _jobs[session_id]

    job["stage"] = "segmenting"
    job["progress"] = 10

    from app.agents.pipeline import run_pipeline, load_utterances_from_text_transcript

    utterances = load_utterances_from_text_transcript(transcript_path)
    logger.info("Loaded %d utterances from text transcript", len(utterances))

    job["stage"] = "analysing"
    job["progress"] = 25

    report = asyncio.run(
        run_pipeline(
            utterances,
            speaker_map,
            session_id=session_id,
            role=role,
            company=company,
            jd_text=jd_text,
            resume_text=resume_text,
        )
    )

    job["progress"] = 95
    _report_path(session_id).write_text(json.dumps(report.dict(), indent=2), encoding="utf-8")
    job["stage"] = "done"
    job["progress"] = 100


@app.get("/api/audio/{session_id}")
def stream_audio(session_id: str, request: Request):
    """Stream the best available audio file for a session (supports range requests for seeking)."""
    try:
        audio_path = _resolve_audio_path(session_id)
    except FileNotFoundError:
        raise HTTPException(404, "No audio found for this session")

    file_size = audio_path.stat().st_size
    content_type = "audio/wav"

    range_header = request.headers.get("range")
    if range_header:
        start, end = 0, file_size - 1
        range_match = range_header.strip().replace("bytes=", "").split("-")
        if range_match[0]:
            start = int(range_match[0])
        if range_match[1]:
            end = int(range_match[1])
        chunk_size = end - start + 1

        def iter_file():
            with open(audio_path, "rb") as f:
                f.seek(start)
                remaining = chunk_size
                while remaining > 0:
                    data = f.read(min(65536, remaining))
                    if not data:
                        break
                    remaining -= len(data)
                    yield data

        return StreamingResponse(
            iter_file(),
            status_code=206,
            media_type=content_type,
            headers={
                "Content-Range": f"bytes {start}-{end}/{file_size}",
                "Accept-Ranges": "bytes",
                "Content-Length": str(chunk_size),
            },
        )

    def iter_full():
        with open(audio_path, "rb") as f:
            while chunk := f.read(65536):
                yield chunk

    return StreamingResponse(
        iter_full(),
        media_type=content_type,
        headers={
            "Accept-Ranges": "bytes",
            "Content-Length": str(file_size),
        },
    )


class AnnotationRequest(BaseModel):
    thread_id: int | None = None
    selected_text: str
    comment: str
    annotation_type: str = "note"   # note | question | flag


@app.get("/api/annotations/{session_id}")
def get_annotations(session_id: str):
    path = settings.sessions_dir / session_id / "annotations.json"
    if not path.exists():
        return {"annotations": []}
    return {"annotations": json.loads(path.read_text(encoding="utf-8"))}


@app.post("/api/annotations/{session_id}")
def save_annotation(session_id: str, body: AnnotationRequest):
    import datetime, uuid
    path = settings.sessions_dir / session_id / "annotations.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    entries = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    entries.append({
        "id": str(uuid.uuid4())[:8],
        "thread_id": body.thread_id,
        "selected_text": body.selected_text,
        "comment": body.comment,
        "annotation_type": body.annotation_type,
        "ts": datetime.datetime.utcnow().isoformat() + "Z",
    })
    path.write_text(json.dumps(entries, indent=2), encoding="utf-8")
    return {"ok": True}


@app.delete("/api/annotations/{session_id}/{annotation_id}")
def delete_annotation(session_id: str, annotation_id: str):
    path = settings.sessions_dir / session_id / "annotations.json"
    if not path.exists():
        raise HTTPException(404, "No annotations found")
    entries = json.loads(path.read_text(encoding="utf-8"))
    entries = [e for e in entries if e.get("id") != annotation_id]
    path.write_text(json.dumps(entries, indent=2), encoding="utf-8")
    return {"ok": True}


class FeedbackRequest(BaseModel):
    thread_id: int | None = None          # null = overall session feedback
    rating: str                           # "good" | "bad" | "mixed"
    tags: list[str] = []                  # e.g. ["wrong_score", "missing_context"]
    comment: str = ""


@app.get("/api/feedback/{session_id}")
def get_feedback(session_id: str):
    path = settings.sessions_dir / session_id / "prompt_feedback.json"
    if not path.exists():
        return {"feedback": []}
    return {"feedback": json.loads(path.read_text(encoding="utf-8"))}


@app.post("/api/feedback/{session_id}")
def save_feedback(session_id: str, body: FeedbackRequest):
    import datetime
    path = settings.sessions_dir / session_id / "prompt_feedback.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    entries = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    entry = {
        "thread_id": body.thread_id,
        "rating": body.rating,
        "tags": body.tags,
        "comment": body.comment,
        "ts": datetime.datetime.utcnow().isoformat() + "Z",
    }
    # Replace existing entry for same thread_id if present
    entries = [e for e in entries if e.get("thread_id") != body.thread_id]
    entries.append(entry)
    path.write_text(json.dumps(entries, indent=2), encoding="utf-8")
    return {"ok": True}


@app.patch("/api/sessions/{session_id}/context")
def update_context(session_id: str, body: UpdateContextRequest):
    """Update role, company, or other metadata for a session."""
    ctx = _load_context(session_id)
    if body.role is not None:
        ctx["role"] = body.role
    if body.company is not None:
        ctx["company"] = body.company
    if body.seniority is not None:
        ctx["seniority"] = body.seniority
    if body.jd_text is not None:
        ctx["jd_text"] = body.jd_text
    if body.resume_text is not None:
        ctx["resume_text"] = body.resume_text
    _save_context(session_id, ctx)
    return {"ok": True, "context": ctx}


# ---------------------------------------------------------------------------
# Entrypoint (called by Electron or CLI)
# ---------------------------------------------------------------------------

def run(port: int = 37421) -> None:
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="info")


if __name__ == "__main__":
    import sys
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 37421
    run(port)
