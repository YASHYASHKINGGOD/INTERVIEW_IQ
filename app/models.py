from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from app.utils import parse_iso8601, to_iso8601


@dataclass(slots=True)
class ChunkMetadata:
    chunk_id: str
    index: int
    filename: str
    relative_path: str
    started_at: datetime
    ended_at: datetime
    start_seconds: float
    end_seconds: float
    sample_rate: int
    channels: int
    frames: int
    status: str = "recorded"
    error: str | None = None
    normalized_relative_path: str | None = None
    channel_relative_paths: dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> dict[str, object]:
        return {
            "chunk_id": self.chunk_id,
            "index": self.index,
            "filename": self.filename,
            "relative_path": self.relative_path,
            "started_at": to_iso8601(self.started_at),
            "ended_at": to_iso8601(self.ended_at),
            "start_seconds": self.start_seconds,
            "end_seconds": self.end_seconds,
            "sample_rate": self.sample_rate,
            "channels": self.channels,
            "frames": self.frames,
            "status": self.status,
            "error": self.error,
            "normalized_relative_path": self.normalized_relative_path,
            "channel_relative_paths": self.channel_relative_paths,
        }

    @classmethod
    def from_dict(cls, payload: dict[str, object]) -> "ChunkMetadata":
        return cls(
            chunk_id=str(payload["chunk_id"]),
            index=int(payload["index"]),
            filename=str(payload["filename"]),
            relative_path=str(payload["relative_path"]),
            started_at=parse_iso8601(str(payload["started_at"])) or datetime.now(UTC),
            ended_at=parse_iso8601(str(payload["ended_at"])) or datetime.now(UTC),
            start_seconds=float(payload["start_seconds"]),
            end_seconds=float(payload["end_seconds"]),
            sample_rate=int(payload["sample_rate"]),
            channels=int(payload["channels"]),
            frames=int(payload["frames"]),
            status=str(payload.get("status", "recorded")),
            error=payload.get("error") if payload.get("error") is None else str(payload["error"]),
            normalized_relative_path=(
                payload.get("normalized_relative_path")
                if payload.get("normalized_relative_path") is None
                else str(payload["normalized_relative_path"])
            ),
            channel_relative_paths={
                str(key): str(value)
                for key, value in (payload.get("channel_relative_paths", {}) or {}).items()
            },
        )


@dataclass(slots=True)
class SessionMetadata:
    session_id: str
    session_name: str
    root_dir: Path
    raw_dir: Path
    transcript_dir: Path
    analysis_dir: Path
    created_at: datetime
    started_at: datetime
    completed_at: datetime | None
    status: str
    audio_device: str
    sample_rate: int
    channels: int
    chunk_seconds: int
    dtype: str = "int16"
    chunk_counter: int = 0
    chunks: list[ChunkMetadata] = field(default_factory=list)
    transcription: dict[str, object] = field(default_factory=dict)

    @property
    def session_json_path(self) -> Path:
        return self.root_dir / "session.json"

    def to_dict(self) -> dict[str, object]:
        return {
            "session_id": self.session_id,
            "session_name": self.session_name,
            "root_dir": str(self.root_dir),
            "created_at": to_iso8601(self.created_at),
            "started_at": to_iso8601(self.started_at),
            "completed_at": to_iso8601(self.completed_at),
            "status": self.status,
            "audio": {
                "device": self.audio_device,
                "sample_rate": self.sample_rate,
                "channels": self.channels,
                "chunk_seconds": self.chunk_seconds,
                "dtype": self.dtype,
            },
            "chunk_counter": self.chunk_counter,
            "chunks": [chunk.to_dict() for chunk in self.chunks],
            "transcription": self.transcription,
        }

    @classmethod
    def from_dict(cls, payload: dict[str, object]) -> "SessionMetadata":
        root_dir = Path(str(payload["root_dir"]))
        audio = payload.get("audio", {})
        if not isinstance(audio, dict):
            raise TypeError("session audio payload must be a dictionary")
        chunks_payload = payload.get("chunks", [])
        if not isinstance(chunks_payload, list):
            raise TypeError("session chunks payload must be a list")
        transcription = payload.get("transcription", {})
        if not isinstance(transcription, dict):
            raise TypeError("session transcription payload must be a dictionary")
        return cls(
            session_id=str(payload["session_id"]),
            session_name=str(payload["session_name"]),
            root_dir=root_dir,
            raw_dir=root_dir / "raw",
            transcript_dir=root_dir / "transcript",
            analysis_dir=root_dir / "analysis",
            created_at=parse_iso8601(str(payload["created_at"])) or datetime.now(UTC),
            started_at=parse_iso8601(str(payload["started_at"])) or datetime.now(UTC),
            completed_at=parse_iso8601(payload.get("completed_at") if payload.get("completed_at") else None),
            status=str(payload["status"]),
            audio_device=str(audio.get("device", "")),
            sample_rate=int(audio.get("sample_rate", 16_000)),
            channels=int(audio.get("channels", 1)),
            chunk_seconds=int(audio.get("chunk_seconds", 60)),
            dtype=str(audio.get("dtype", "int16")),
            chunk_counter=int(payload.get("chunk_counter", 0)),
            chunks=[ChunkMetadata.from_dict(item) for item in chunks_payload],
            transcription=transcription,
        )


@dataclass(slots=True)
class TranscriptSegment:
    segment_id: str
    chunk_id: str
    start: float
    end: float
    text: str
    speaker: str | None = None
    confidence: float | None = None

    def to_dict(self) -> dict[str, object]:
        return {
            "segment_id": self.segment_id,
            "chunk_id": self.chunk_id,
            "start": round(self.start, 3),
            "end": round(self.end, 3),
            "text": self.text,
            "speaker": self.speaker,
            "confidence": self.confidence,
        }


@dataclass(slots=True)
class DiarizationTurn:
    start: float
    end: float
    speaker: str

    def to_dict(self) -> dict[str, object]:
        return {
            "start": round(self.start, 3),
            "end": round(self.end, 3),
            "speaker": self.speaker,
        }


@dataclass(slots=True)
class ConversationTurn:
    turn_id: str
    speaker: str
    start: float
    end: float
    text: str
    segment_ids: list[str]

    def to_dict(self) -> dict[str, object]:
        return {
            "turn_id": self.turn_id,
            "speaker": self.speaker,
            "start": round(self.start, 3),
            "end": round(self.end, 3),
            "text": self.text,
            "segment_ids": self.segment_ids,
        }
