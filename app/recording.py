from __future__ import annotations

from collections.abc import Callable
from threading import Event
import wave
from dataclasses import dataclass
from pathlib import Path
from time import monotonic

from app.console import Console

class SetupError(RuntimeError):
    pass

from app.models import ChunkMetadata, SessionMetadata
from app.session_store import SessionStore, chunk_path
from app.utils import format_seconds, utc_now


FRAME_BLOCK_SIZE = 4_096


@dataclass(slots=True)
class AudioDevice:
    index: int
    name: str
    max_input_channels: int
    default_samplerate: int


def _load_sounddevice():
    try:
        import sounddevice as sd  # type: ignore
    except ImportError as exc:
        raise SetupError(
            "Missing Python package 'sounddevice'. Install project dependencies inside a Python 3.11 virtual environment."
        ) from exc
    return sd


def list_input_devices() -> list[AudioDevice]:
    sd = _load_sounddevice()
    devices = []
    for index, payload in enumerate(sd.query_devices()):
        max_input = int(payload.get("max_input_channels", 0))
        if max_input <= 0:
            continue
        default_samplerate = int(payload.get("default_samplerate", 16_000) or 16_000)
        devices.append(
            AudioDevice(
                index=index,
                name=str(payload.get("name", f"device-{index}")),
                max_input_channels=max_input,
                default_samplerate=default_samplerate,
            )
        )
    return devices


def resolve_input_device(device_query: str | None) -> AudioDevice:
    devices = list_input_devices()
    if not devices:
        raise SetupError("No input devices were found. Verify your microphone or aggregate device is available.")
    if not device_query:
        return devices[0]
    if device_query.isdigit():
        device_index = int(device_query)
        for device in devices:
            if device.index == device_index:
                return device
    lowered_query = device_query.lower()
    for device in devices:
        if lowered_query in device.name.lower():
            return device
    available = ", ".join(f"{device.index}:{device.name}" for device in devices)
    raise SetupError(f"Input device '{device_query}' was not found. Available input devices: {available}")


def determine_recording_settings(
    device: AudioDevice,
    *,
    requested_sample_rate: int | None = None,
    requested_channels: int | None = None,
) -> tuple[int, int]:
    sample_rate = requested_sample_rate or device.default_samplerate or 16_000
    # Aggregate devices often expose microphone and virtual loopback inputs on separate channels.
    # Defaulting to the full input width preserves both sides of the conversation.
    channels = requested_channels or device.max_input_channels
    channels = min(channels, device.max_input_channels)
    if channels <= 0:
        raise SetupError(f"Input device '{device.name}' does not expose readable input channels.")
    return int(sample_rate), int(channels)


def inspect_devices(console: Console) -> None:
    devices = list_input_devices()
    if not devices:
        console.print("No input devices were found.")
        return
    console.print("Available input devices:\n")
    for device in devices:
        console.print(
            f"  [{device.index}] {device.name} | input_channels={device.max_input_channels} | default_samplerate={device.default_samplerate}"
        )
    console.print(
        "\nUse your BlackHole-based aggregate device with `python -m app record --device \"<name>\"`."
    )


def _write_wave_file(path: Path, *, channels: int, sample_rate: int, frames: list[bytes]) -> int:
    total_bytes = sum(len(frame) for frame in frames)
    sample_width = 2
    with wave.open(str(path), "wb") as wave_file:
        wave_file.setnchannels(channels)
        wave_file.setsampwidth(sample_width)
        wave_file.setframerate(sample_rate)
        for frame in frames:
            wave_file.writeframes(frame)
    return total_bytes // (sample_width * channels)


def record_session(
    *,
    store: SessionStore,
    session_name: str,
    device_query: str | None,
    chunk_seconds: int,
    console: Console,
    sample_rate: int | None = None,
    channels: int | None = None,
    stop_event: Event | None = None,
    pause_event: Event | None = None,
    on_session_started: Callable[[SessionMetadata], None] | None = None,
) -> SessionMetadata:
    device = resolve_input_device(device_query)
    resolved_sample_rate, resolved_channels = determine_recording_settings(
        device,
        requested_sample_rate=sample_rate,
        requested_channels=channels,
    )
    session = store.create_session(
        session_name=session_name,
        audio_device=device.name,
        sample_rate=resolved_sample_rate,
        channels=resolved_channels,
        chunk_seconds=chunk_seconds,
    )
    if on_session_started is not None:
        on_session_started(session)

    sd = _load_sounddevice()
    frames_per_chunk = resolved_sample_rate * chunk_seconds
    started_monotonic = monotonic()
    console.print(f"Recording with device: {device.name}")
    console.print(f"Session id: {session.session_id}")
    console.print(f"Chunk length: {chunk_seconds}s")
    console.print("Press Ctrl+C to stop recording.\n")

    try:
        with sd.RawInputStream(
            samplerate=resolved_sample_rate,
            blocksize=FRAME_BLOCK_SIZE,
            channels=resolved_channels,
            dtype="int16",
            device=device.index,
        ) as stream:
            chunk_index = 0
            while True:
                chunk_index += 1
                chunk_buffers: list[bytes] = []
                frames_captured = 0
                chunk_started_at = utc_now()
                while frames_captured < frames_per_chunk:
                    if stop_event is not None and stop_event.is_set():
                        break
                    if pause_event is not None and pause_event.is_set():
                        # Drain audio to prevent buffer overflow without saving
                        stream.read(FRAME_BLOCK_SIZE)
                        continue
                    requested_frames = min(FRAME_BLOCK_SIZE, frames_per_chunk - frames_captured)
                    data, overflowed = stream.read(requested_frames)
                    if overflowed:
                        console.print(
                            f"[warning] Audio overflow detected while capturing chunk {chunk_index:04d}. Recording continues."
                        )
                    chunk_buffers.append(data)
                    frames_captured += len(data) // (2 * resolved_channels)

                if frames_captured == 0 and stop_event is not None and stop_event.is_set():
                    session = store.mark_recording_completed(session.session_id, stop_reason="ui_stopped")
                    console.print("\nRecording stopped from the UI. Raw chunks preserved.")
                    return session

                chunk_ended_at = utc_now()
                start_seconds = (chunk_index - 1) * chunk_seconds
                end_seconds = start_seconds + (frames_captured / resolved_sample_rate)
                output_path = chunk_path(session, chunk_index)
                frame_count = _write_wave_file(
                    output_path,
                    channels=resolved_channels,
                    sample_rate=resolved_sample_rate,
                    frames=chunk_buffers,
                )
                chunk = ChunkMetadata(
                    chunk_id=f"chunk_{chunk_index:04d}",
                    index=chunk_index,
                    filename=output_path.name,
                    relative_path=str(output_path.relative_to(session.root_dir)),
                    started_at=chunk_started_at,
                    ended_at=chunk_ended_at,
                    start_seconds=float(start_seconds),
                    end_seconds=float(end_seconds),
                    sample_rate=resolved_sample_rate,
                    channels=resolved_channels,
                    frames=frame_count,
                )
                session = store.append_chunk(session.session_id, chunk)
                elapsed = monotonic() - started_monotonic
                console.print(
                    f"Saved {chunk.filename} | chunk={chunk.index} | elapsed={format_seconds(elapsed)} | last_flush={chunk.filename}"
                )
                if stop_event is not None and stop_event.is_set():
                    session = store.mark_recording_completed(session.session_id, stop_reason="ui_stopped")
                    console.print("\nRecording stopped from the UI. Raw chunks preserved.")
                    return session
    except KeyboardInterrupt:
        session = store.mark_recording_completed(session.session_id, stop_reason="user_stopped")
        console.print("\nRecording stopped by user. Raw chunks preserved.")
        return session
    except Exception as exc:  # noqa: BLE001
        session = store.mark_recording_incomplete(session.session_id, error=str(exc))
        console.print(f"\nRecording failed. Saved chunks were preserved. Error: {exc}")
        raise
