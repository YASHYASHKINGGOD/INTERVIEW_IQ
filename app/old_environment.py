from __future__ import annotations

import platform
import shutil
import sys
from pathlib import Path


class SetupError(RuntimeError):
    """Raised when the local runtime or dependency setup is incomplete."""


def ensure_supported_python() -> None:
    version = sys.version_info
    if (version.major, version.minor) < (3, 11) or (version.major, version.minor) >= (3, 13):
        raise SetupError(
            "Python 3.11 is required for this project. Install python@3.11 and create a dedicated virtual environment."
        )


def ensure_macos() -> None:
    if platform.system() != "Darwin":
        raise SetupError("This v1 implementation targets macOS audio capture only.")


def ensure_command(command: str, install_hint: str) -> str:
    resolved = shutil.which(command)
    if not resolved:
        raise SetupError(f"Missing required command '{command}'. Install it first. Suggested command: {install_hint}")
    return resolved


def ensure_hf_token(token: str | None) -> str:
    if not token:
        raise SetupError("Missing HF_TOKEN. Copy .env.example to .env and set your Hugging Face access token.")
    return token


def project_root_from(path: Path | None = None) -> Path:
    return (path or Path.cwd()).resolve()

