from __future__ import annotations

import json
from pathlib import Path

from app.models import ChunkMetadata, SessionMetadata
from app.utils import ensure_directory, slugify, utc_now, write_json


class SessionStore:
    def __init__(self, base_dir: Path) -> None:
        self.base_dir = ensure_directory(base_dir)

    def create_session(
        self,
        *,
        session_name: str,
        audio_device: str,
        sample_rate: int,
        channels: int,
        chunk_seconds: int,
    ) -> SessionMetadata:
        started_at = utc_now()
        session_id = f"{started_at.strftime('%Y%m%d_%H%M%S')}_{slugify(session_name)}"
        root_dir = ensure_directory(self.base_dir / session_id)
        raw_dir = ensure_directory(root_dir / "raw")
        transcript_dir = ensure_directory(root_dir / "transcript")
        analysis_dir = ensure_directory(root_dir / "analysis")
        session = SessionMetadata(
            session_id=session_id,
            session_name=session_name,
            root_dir=root_dir,
            raw_dir=raw_dir,
            transcript_dir=transcript_dir,
            analysis_dir=analysis_dir,
            created_at=started_at,
            started_at=started_at,
            completed_at=None,
            status="recording",
            audio_device=audio_device,
            sample_rate=sample_rate,
            channels=channels,
            chunk_seconds=chunk_seconds,
        )
        self.save(session)
        return session

    def load(self, session_id: str) -> SessionMetadata:
        session_path = self.base_dir / session_id / "session.json"
        if not session_path.exists():
            raise FileNotFoundError(f"Session '{session_id}' does not exist under {self.base_dir}")
        payload = json.loads(session_path.read_text(encoding="utf-8"))
        if not isinstance(payload, dict):
            raise TypeError("Session payload must be a JSON object")
        return SessionMetadata.from_dict(payload)

    def save(self, session: SessionMetadata) -> None:
        write_json(session.session_json_path, session.to_dict())

    def append_chunk(self, session_id: str, chunk: ChunkMetadata) -> SessionMetadata:
        session = self.load(session_id)
        session.chunks.append(chunk)
        session.chunk_counter = len(session.chunks)
        self.save(session)
        return session

    def update_chunk(self, session_id: str, chunk: ChunkMetadata) -> SessionMetadata:
        session = self.load(session_id)
        for index, existing in enumerate(session.chunks):
            if existing.chunk_id == chunk.chunk_id:
                session.chunks[index] = chunk
                self.save(session)
                return session
        raise KeyError(f"Chunk '{chunk.chunk_id}' not found in session '{session_id}'")

    def mark_recording_completed(self, session_id: str, *, stop_reason: str) -> SessionMetadata:
        session = self.load(session_id)
        session.status = "completed"
        session.completed_at = utc_now()
        session.transcription.setdefault("recording_summary", {})
        summary = session.transcription["recording_summary"]
        if isinstance(summary, dict):
            summary["stop_reason"] = stop_reason
        self.save(session)
        return session

    def mark_recording_incomplete(self, session_id: str, *, error: str) -> SessionMetadata:
        session = self.load(session_id)
        session.status = "incomplete"
        session.completed_at = utc_now()
        session.transcription.setdefault("recording_summary", {})
        summary = session.transcription["recording_summary"]
        if isinstance(summary, dict):
            summary["error"] = error
        self.save(session)
        return session

    def update_transcription(self, session_id: str, *, status: str, payload: dict[str, object]) -> SessionMetadata:
        session = self.load(session_id)
        session.status = status
        session.transcription = {**session.transcription, **payload}
        if status in {"transcribed", "partial_transcription"}:
            session.completed_at = utc_now()
        self.save(session)
        return session


def chunk_path(session: SessionMetadata, chunk_index: int) -> Path:
    return session.raw_dir / f"chunk_{chunk_index:04d}.wav"
