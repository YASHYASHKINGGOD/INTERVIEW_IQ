from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(slots=True)
class Settings:
    project_root: Path
    sessions_dir: Path
    hf_token: str | None
    default_device: str | None
    whisper_model: str
    whisper_device: str
    whisper_compute_type: str
    whisper_task: str
    chunk_seconds: int


def _load_dotenv(project_root: Path) -> None:
    env_path = project_root / ".env"
    if not env_path.exists():
        return

    try:
        from dotenv import load_dotenv  # type: ignore
    except ImportError:
        for raw_line in env_path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip())
    else:
        load_dotenv(env_path)


def _normalize_whisper_task(value: str | None) -> str:
    task = (value or "translate").strip().lower()
    if task in {"transcribe", "translate"}:
        return task
    return "translate"


def load_settings(project_root: Path | None = None) -> Settings:
    root = (project_root or Path.cwd()).resolve()
    _load_dotenv(root)
    sessions_dir = Path(os.getenv("SESSIONS_DIR", root / "sessions"))
    if not sessions_dir.is_absolute():
        sessions_dir = (root / sessions_dir).resolve()
    return Settings(
        project_root=root,
        sessions_dir=sessions_dir,
        hf_token=os.getenv("HF_TOKEN"),
        default_device=os.getenv("INTERVIEW_DEVICE"),
        whisper_model=os.getenv("WHISPER_MODEL", "small"),
        whisper_device=os.getenv("WHISPER_DEVICE", "cpu"),
        whisper_compute_type=os.getenv("WHISPER_COMPUTE_TYPE", "int8"),
        whisper_task=_normalize_whisper_task(os.getenv("WHISPER_TASK")),
        chunk_seconds=int(os.getenv("CHUNK_SECONDS", "60")),
    )
