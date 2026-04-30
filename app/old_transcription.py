from __future__ import annotations

import json
import inspect
import subprocess
import wave
from dataclasses import dataclass
from io import IOBase
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F
import torchaudio

from app.config import Settings
from app.console import Console
from app.environment import SetupError, ensure_command
from app.models import ChunkMetadata, ConversationTurn, DiarizationTurn, SessionMetadata, TranscriptSegment
from app.session_store import SessionStore
from app.utils import ensure_directory, format_seconds, format_srt_timestamp, write_json


@dataclass(slots=True)
class ChunkProcessingResult:
    chunk: ChunkMetadata
    segments: list[TranscriptSegment]
    normalized_path: Path | None
    channel_paths: dict[int, Path] | None = None
    error: str | None = None


@dataclass(slots=True)
class CompatAudioMetaData:
    sample_rate: int
    num_frames: int
    num_channels: int
    bits_per_sample: int
    encoding: str


def _patch_huggingface_hub_for_pyannote() -> None:
    try:
        import huggingface_hub  # type: ignore
        import huggingface_hub.file_download as hf_file_download  # type: ignore
    except ImportError as exc:
        raise SetupError(
            "Missing Python package 'huggingface_hub'. It is required for diarization model downloads."
        ) from exc

    original = getattr(huggingface_hub, "hf_hub_download", None)
    if original is None:
        raise SetupError("huggingface_hub.hf_hub_download is unavailable in the current environment.")

    if "use_auth_token" in inspect.signature(original).parameters:
        return

    if getattr(original, "_codex_accepts_use_auth_token", False):
        return

    def compat_hf_hub_download(*args, **kwargs):
        if "use_auth_token" in kwargs and "token" not in kwargs:
            kwargs["token"] = kwargs.pop("use_auth_token")
        else:
            kwargs.pop("use_auth_token", None)
        return original(*args, **kwargs)

    compat_hf_hub_download._codex_accepts_use_auth_token = True  # type: ignore[attr-defined]
    huggingface_hub.hf_hub_download = compat_hf_hub_download  # type: ignore[attr-defined]
    hf_file_download.hf_hub_download = compat_hf_hub_download  # type: ignore[attr-defined]


def _patch_torchaudio_for_pyannote() -> None:
    try:
        import soundfile as sf  # type: ignore
    except ImportError as exc:
        raise SetupError(
            "Missing Python package 'soundfile'. It is required to provide torchaudio compatibility for pyannote."
        ) from exc

    torchaudio.AudioMetaData = CompatAudioMetaData  # type: ignore[attr-defined]

    def list_audio_backends() -> list[str]:
        return ["soundfile"]

    torchaudio.list_audio_backends = list_audio_backends  # type: ignore[attr-defined]

    def info(file: str | Path | IOBase, backend: str | None = None):  # noqa: ARG001
        with sf.SoundFile(file) as handle:
            subtype = handle.subtype or ""
            digits = "".join(character for character in subtype if character.isdigit())
            bits = int(digits) if digits else 0
            return torchaudio.AudioMetaData(  # type: ignore[attr-defined]
                sample_rate=int(handle.samplerate),
                num_frames=int(len(handle)),
                num_channels=int(handle.channels),
                bits_per_sample=bits,
                encoding=subtype or "PCM",
            )

    torchaudio.info = info  # type: ignore[attr-defined]

    def load(
        file: str | Path | IOBase,
        *,
        frame_offset: int = 0,
        num_frames: int = -1,
        backend: str | None = None,  # noqa: ARG001
        normalize: bool = True,  # noqa: ARG001
    ):
        with sf.SoundFile(file) as handle:
            if frame_offset:
                handle.seek(frame_offset)
            frames_to_read = -1 if num_frames in {-1, None} else int(num_frames)
            waveform = handle.read(frames=frames_to_read, dtype="float32", always_2d=True)
            sample_rate = int(handle.samplerate)
        tensor = torch.from_numpy(np.asarray(waveform, dtype=np.float32)).transpose(0, 1).contiguous()
        return tensor, sample_rate

    torchaudio.load = load  # type: ignore[attr-defined]

    if not hasattr(torchaudio, "functional") or not hasattr(torchaudio.functional, "resample"):
        class _Functional:
            @staticmethod
            def resample(waveform: torch.Tensor, orig_freq: int, new_freq: int) -> torch.Tensor:
                if orig_freq == new_freq:
                    return waveform
                if waveform.ndim == 1:
                    waveform = waveform.unsqueeze(0)
                target_length = max(int(round(waveform.shape[-1] * new_freq / orig_freq)), 1)
                resampled = F.interpolate(
                    waveform.unsqueeze(0),
                    size=target_length,
                    mode="linear",
                    align_corners=False,
                )
                return resampled.squeeze(0)

        torchaudio.functional = _Functional()  # type: ignore[attr-defined]


def _patch_torch_serialization_for_pyannote() -> None:
    serialization = getattr(torch, "serialization", None)
    if serialization is not None and hasattr(serialization, "add_safe_globals"):
        serialization.add_safe_globals([torch.torch_version.TorchVersion])

    original_torch_load = getattr(torch, "load", None)
    if original_torch_load is None or getattr(original_torch_load, "_codex_accepts_pyannote_weights", False):
        return

    def compat_torch_load(*args, **kwargs):
        kwargs.setdefault("weights_only", False)
        return original_torch_load(*args, **kwargs)

    compat_torch_load._codex_accepts_pyannote_weights = True  # type: ignore[attr-defined]
    torch.load = compat_torch_load  # type: ignore[assignment]
    if serialization is not None and getattr(serialization, "load", None) is original_torch_load:
        serialization.load = compat_torch_load  # type: ignore[assignment]


def _load_whisper_model(model_name: str, device: str, compute_type: str):
    try:
        from faster_whisper import WhisperModel  # type: ignore
    except ImportError as exc:
        raise SetupError(
            "Missing Python package 'faster-whisper'. Install project dependencies inside a Python 3.11 virtual environment."
        ) from exc
    return WhisperModel(model_name, device=device, compute_type=compute_type)


def _load_pyannote_pipeline(hf_token: str):
    _patch_huggingface_hub_for_pyannote()
    _patch_torchaudio_for_pyannote()
    _patch_torch_serialization_for_pyannote()
    try:
        from pyannote.audio import Pipeline  # type: ignore
        from pyannote.audio.core.task import Problem, Resolution, Specifications  # type: ignore
    except ImportError as exc:
        raise SetupError(
            "Missing Python package 'pyannote.audio'. Install project dependencies inside a Python 3.11 virtual environment."
        ) from exc
    serialization = getattr(torch, "serialization", None)
    if serialization is not None and hasattr(serialization, "add_safe_globals"):
        serialization.add_safe_globals([Specifications, Problem, Resolution])
    try:
        pipeline = Pipeline.from_pretrained("pyannote/speaker-diarization-3.1", use_auth_token=hf_token)
    except AttributeError as exc:
        if "'NoneType' object has no attribute 'eval'" in str(exc):
            raise RuntimeError(
                "Pyannote diarization could not load because one of the gated models is not available. "
                "Accept access for both 'pyannote/speaker-diarization-3.1' and 'pyannote/segmentation-3.0', "
                "confirm HF_TOKEN is set, and retry."
            ) from exc
        raise
    segmentation_model = getattr(pipeline, "segmentation", None)
    if segmentation_model is None:
        raise RuntimeError(
            "Pyannote diarization model is unavailable. Accept access for both "
            "'pyannote/speaker-diarization-3.1' and 'pyannote/segmentation-3.0' on Hugging Face, "
            "then retry with a valid HF_TOKEN."
        )
    return pipeline


def inspect_wav_channel_levels(input_path: Path) -> list[float]:
    with wave.open(str(input_path), "rb") as source:
        channels = source.getnchannels()
        sample_width = source.getsampwidth()
        frames = source.getnframes()
        raw_frames = source.readframes(frames)

    if channels <= 0:
        return []
    if not raw_frames:
        return [0.0] * channels

    if sample_width == 1:
        samples = np.frombuffer(raw_frames, dtype=np.uint8).astype(np.float32) - 128.0
    elif sample_width == 2:
        samples = np.frombuffer(raw_frames, dtype=np.int16).astype(np.float32)
    elif sample_width == 4:
        samples = np.frombuffer(raw_frames, dtype=np.int32).astype(np.float32)
    else:
        return [0.0] * channels

    remainder = samples.size % channels
    if remainder:
        samples = samples[: samples.size - remainder]
    if samples.size == 0:
        return [0.0] * channels

    matrix = samples.reshape(-1, channels)
    return [
        float(np.sqrt(np.mean(np.square(matrix[:, channel_index]), dtype=np.float64)))
        for channel_index in range(channels)
    ]


def choose_dominant_mono_channel(
    input_path: Path,
    *,
    minimum_rms: float = 5.0,
    dominance_ratio: float = 3.0,
) -> int | None:
    levels = inspect_wav_channel_levels(input_path)
    if len(levels) <= 1:
        return None

    ranked = sorted(enumerate(levels), key=lambda item: item[1], reverse=True)
    channel_index, strongest_level = ranked[0]
    if strongest_level < minimum_rms:
        return None

    next_level = ranked[1][1] if len(ranked) > 1 else 0.0
    if next_level <= 0.0:
        return channel_index
    if strongest_level >= next_level * dominance_ratio:
        return channel_index
    return None


def choose_active_transcription_channels(
    input_path: Path,
    *,
    minimum_rms: float = 5.0,
) -> list[int]:
    levels = inspect_wav_channel_levels(input_path)
    active = [channel_index for channel_index, level in enumerate(levels) if level >= minimum_rms]
    if active:
        return active
    if levels:
        return [0]
    return []


def speaker_label_for_channel(channel_index: int) -> str:
    if channel_index == 0:
        return "MIC"
    if channel_index == 1:
        return "SPEAKER"
    return f"CHANNEL_{channel_index + 1:02d}"


def build_normalize_command(
    ffmpeg_binary: str,
    *,
    input_path: Path,
    output_path: Path,
    selected_channel: int | None,
) -> list[str]:
    command = [
        ffmpeg_binary,
        "-y",
        "-i",
        str(input_path),
    ]
    if selected_channel is not None:
        command.extend(["-filter:a", f"pan=mono|c0=c{selected_channel}"])
    command.extend(
        [
            "-ar",
            "16000",
            "-ac",
            "1",
            "-c:a",
            "pcm_s16le",
            str(output_path),
        ]
    )
    return command


def normalize_chunk(ffmpeg_binary: str, *, input_path: Path, output_path: Path) -> int | None:
    ensure_directory(output_path.parent)
    selected_channel = choose_dominant_mono_channel(input_path)
    command = build_normalize_command(
        ffmpeg_binary,
        input_path=input_path,
        output_path=output_path,
        selected_channel=selected_channel,
    )
    result = subprocess.run(command, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or "ffmpeg failed to normalize the audio chunk")
    return selected_channel


def normalize_chunk_channel(
    ffmpeg_binary: str,
    *,
    input_path: Path,
    output_path: Path,
    channel_index: int,
) -> None:
    ensure_directory(output_path.parent)
    command = build_normalize_command(
        ffmpeg_binary,
        input_path=input_path,
        output_path=output_path,
        selected_channel=channel_index,
    )
    result = subprocess.run(command, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or "ffmpeg failed to normalize the audio chunk channel")


def transcribe_normalized_chunk(
    model,
    chunk: ChunkMetadata,
    normalized_path: Path,
    *,
    task: str,
    segment_suffix: str | None = None,
) -> list[TranscriptSegment]:
    segments, _info = model.transcribe(
        str(normalized_path),
        task=task,
        beam_size=5,
        vad_filter=True,
        word_timestamps=False,
    )
    transcript_segments: list[TranscriptSegment] = []
    for local_index, segment in enumerate(segments, start=1):
        confidence = None
        if getattr(segment, "avg_logprob", None) is not None:
            confidence = float(segment.avg_logprob)
        transcript_segments.append(
            TranscriptSegment(
                segment_id=(
                    f"{chunk.chunk_id}_{segment_suffix}_seg_{local_index:04d}"
                    if segment_suffix
                    else f"{chunk.chunk_id}_seg_{local_index:04d}"
                ),
                chunk_id=chunk.chunk_id,
                start=chunk.start_seconds + float(segment.start),
                end=chunk.start_seconds + float(segment.end),
                text=str(segment.text).strip(),
                confidence=confidence,
            )
        )
    return transcript_segments


def label_transcript_segments(
    segments: list[TranscriptSegment],
    *,
    speaker: str,
) -> list[TranscriptSegment]:
    return [
        TranscriptSegment(
            segment_id=segment.segment_id,
            chunk_id=segment.chunk_id,
            start=segment.start,
            end=segment.end,
            text=segment.text,
            speaker=speaker,
            confidence=segment.confidence,
        )
        for segment in segments
    ]


def concatenate_normalized_audio(paths: list[Path], output_path: Path) -> None:
    if not paths:
        raise ValueError("No normalized chunk paths were provided")
    ensure_directory(output_path.parent)
    with wave.open(str(paths[0]), "rb") as first_source:
        params = first_source.getparams()
        frames = [first_source.readframes(first_source.getnframes())]
    for path in paths[1:]:
        with wave.open(str(path), "rb") as source:
            if source.getparams()[:3] != params[:3]:
                raise RuntimeError("Normalized chunk audio parameters do not match, cannot concatenate session audio.")
            frames.append(source.readframes(source.getnframes()))
    with wave.open(str(output_path), "wb") as target:
        target.setparams(params)
        for chunk_frames in frames:
            target.writeframes(chunk_frames)


def normalize_diarization_turns(turns: list[DiarizationTurn]) -> list[DiarizationTurn]:
    mapping: dict[str, str] = {}
    normalized: list[DiarizationTurn] = []
    for turn in sorted(turns, key=lambda item: (item.start, item.end)):
        if turn.speaker not in mapping:
            mapping[turn.speaker] = f"SPEAKER_{len(mapping):02d}"
        normalized.append(DiarizationTurn(start=turn.start, end=turn.end, speaker=mapping[turn.speaker]))
    return normalized


def diarize_session_audio(session_audio_path: Path, *, hf_token: str) -> list[DiarizationTurn]:
    pipeline = _load_pyannote_pipeline(hf_token)
    try:
        diarization = pipeline(str(session_audio_path))
    except AttributeError as exc:
        if "'NoneType' object has no attribute 'eval'" in str(exc):
            raise RuntimeError(
                "Pyannote diarization could not start because one of the gated models is not available. "
                "Accept access for both 'pyannote/speaker-diarization-3.1' and 'pyannote/segmentation-3.0', "
                "confirm HF_TOKEN is set, and retry."
            ) from exc
        raise
    turns = [
        DiarizationTurn(
            start=float(segment.start),
            end=float(segment.end),
            speaker=str(speaker),
        )
        for segment, _track, speaker in diarization.itertracks(yield_label=True)
    ]
    return normalize_diarization_turns(turns)


def assign_speakers_to_segments(
    segments: list[TranscriptSegment],
    diarization_turns: list[DiarizationTurn],
) -> list[TranscriptSegment]:
    if not diarization_turns:
        return segments
    assigned: list[TranscriptSegment] = []
    for segment in segments:
        best_speaker = None
        best_overlap = 0.0
        midpoint = (segment.start + segment.end) / 2
        for turn in diarization_turns:
            overlap = max(0.0, min(segment.end, turn.end) - max(segment.start, turn.start))
            if overlap > best_overlap:
                best_overlap = overlap
                best_speaker = turn.speaker
            elif best_overlap == 0.0 and turn.start <= midpoint <= turn.end:
                best_speaker = turn.speaker
        assigned.append(
            TranscriptSegment(
                segment_id=segment.segment_id,
                chunk_id=segment.chunk_id,
                start=segment.start,
                end=segment.end,
                text=segment.text,
                speaker=best_speaker or "UNKNOWN",
                confidence=segment.confidence,
            )
        )
    return assigned


def group_conversation_turns(segments: list[TranscriptSegment]) -> list[ConversationTurn]:
    turns: list[ConversationTurn] = []
    for segment in segments:
        speaker = segment.speaker or "UNKNOWN"
        if turns and turns[-1].speaker == speaker:
            turns[-1].end = segment.end
            turns[-1].text = f"{turns[-1].text} {segment.text}".strip()
            turns[-1].segment_ids.append(segment.segment_id)
            continue
        turns.append(
            ConversationTurn(
                turn_id=f"turn_{len(turns) + 1:04d}",
                speaker=speaker,
                start=segment.start,
                end=segment.end,
                text=segment.text.strip(),
                segment_ids=[segment.segment_id],
            )
        )
    return turns


def render_plain_text(segments: list[TranscriptSegment]) -> str:
    lines = []
    for segment in segments:
        speaker = segment.speaker or "UNKNOWN"
        lines.append(f"[{format_seconds(segment.start)} - {format_seconds(segment.end)}] {speaker}: {segment.text}")
    return "\n".join(lines) + ("\n" if lines else "")


def render_srt(segments: list[TranscriptSegment]) -> str:
    entries = []
    for index, segment in enumerate(segments, start=1):
        speaker = segment.speaker or "UNKNOWN"
        entries.append(
            "\n".join(
                [
                    str(index),
                    f"{format_srt_timestamp(segment.start)} --> {format_srt_timestamp(segment.end)}",
                    f"{speaker}: {segment.text}",
                ]
            )
        )
    return "\n\n".join(entries) + ("\n" if entries else "")


def write_segments_jsonl(path: Path, segments: list[TranscriptSegment]) -> None:
    ensure_directory(path.parent)
    with path.open("w", encoding="utf-8") as handle:
        for segment in segments:
            handle.write(json.dumps(segment.to_dict(), ensure_ascii=False) + "\n")


def load_segments_from_transcript_json(path: Path) -> tuple[dict[str, object], list[TranscriptSegment]]:
    if not path.exists():
        raise FileNotFoundError(f"Transcript artifact '{path}' does not exist. Run transcription before diarization.")
    payload = json.loads(path.read_text(encoding="utf-8"))
    raw_segments = payload.get("segments", [])
    if not isinstance(raw_segments, list) or not raw_segments:
        raise SetupError("Transcript JSON does not contain any segments to diarize.")
    segments = [
        TranscriptSegment(
            segment_id=str(item["segment_id"]),
            chunk_id=str(item["chunk_id"]),
            start=float(item["start"]),
            end=float(item["end"]),
            text=str(item["text"]),
            speaker=None if item.get("speaker") is None else str(item["speaker"]),
            confidence=None if item.get("confidence") is None else float(item["confidence"]),
        )
        for item in raw_segments
        if isinstance(item, dict)
    ]
    if not segments:
        raise SetupError("Transcript JSON does not contain any usable segments to diarize.")
    return payload, sorted(segments, key=lambda item: item.start)


def build_chunk_inventory(session: SessionMetadata) -> list[dict[str, object]]:
    inventory: list[dict[str, object]] = []
    for chunk in session.chunks:
        item = chunk.to_dict()
        inventory.append(item)
    return inventory


def ensure_session_audio_file(session: SessionMetadata) -> Path:
    normalized_dir = ensure_directory(session.transcript_dir / "normalized")
    session_audio_path = normalized_dir / "session_audio.wav"
    if session_audio_path.exists():
        return session_audio_path

    normalized_paths: list[Path] = []
    for chunk in session.chunks:
        if chunk.normalized_relative_path:
            candidate = session.root_dir / chunk.normalized_relative_path
        else:
            candidate = normalized_dir / chunk.filename
        if candidate.exists():
            normalized_paths.append(candidate)

    if not normalized_paths:
        raise SetupError(
            "No normalized audio was found for this session. Run transcription first, then retry diarization."
        )

    concatenate_normalized_audio(normalized_paths, session_audio_path)
    return session_audio_path


def write_transcript_artifacts(
    *,
    session: SessionMetadata,
    settings: Settings,
    segments: list[TranscriptSegment],
    diarization_turns: list[DiarizationTurn],
    diarization_error: str | None,
) -> tuple[Path, Path, Path, Path, Path]:
    turns = group_conversation_turns(segments)
    transcript_txt_path = session.transcript_dir / "transcript.txt"
    transcript_srt_path = session.transcript_dir / "transcript.srt"
    transcript_json_path = session.transcript_dir / "transcript.json"
    segments_jsonl_path = session.transcript_dir / "segments.jsonl"
    qa_input_path = session.analysis_dir / "qa_input.json"

    transcript_txt_path.write_text(render_plain_text(segments), encoding="utf-8")
    transcript_srt_path.write_text(render_srt(segments), encoding="utf-8")
    write_segments_jsonl(segments_jsonl_path, segments)

    failed_chunks = [chunk for chunk in session.chunks if chunk.status == "failed"]
    incomplete_chunks = [chunk for chunk in session.chunks if chunk.status != "transcribed"]
    final_status = "partial_transcription" if failed_chunks or incomplete_chunks or diarization_error else "transcribed"
    speakers = sorted({segment.speaker for segment in segments if segment.speaker})
    transcript_payload = {
        "session": {
            "session_id": session.session_id,
            "session_name": session.session_name,
            "status": final_status,
            "audio_device": session.audio_device,
            "sample_rate": session.sample_rate,
            "channels": session.channels,
            "chunk_seconds": session.chunk_seconds,
        },
        "transcription": {
            "model": settings.whisper_model,
            "compute_type": settings.whisper_compute_type,
            "device": settings.whisper_device,
            "task": settings.whisper_task,
            "diarization_model": "pyannote/speaker-diarization-3.1",
            "diarization_error": diarization_error,
            "chunk_errors": [chunk.error for chunk in failed_chunks if chunk.error],
        },
        "chunks": build_chunk_inventory(session),
        "diarization_turns": [turn.to_dict() for turn in diarization_turns],
        "speakers": speakers,
        "segments": [segment.to_dict() for segment in segments],
    }
    write_json(transcript_json_path, transcript_payload)
    write_json(
        qa_input_path,
        {
            "session_id": session.session_id,
            "session_name": session.session_name,
            "turns": [turn.to_dict() for turn in turns],
        },
    )
    return transcript_txt_path, transcript_json_path, segments_jsonl_path, transcript_srt_path, qa_input_path


def process_session_diarization(
    *,
    store: SessionStore,
    session_id: str,
    settings: Settings,
    console: Console,
) -> SessionMetadata:
    if not settings.hf_token:
        raise SetupError("HF_TOKEN not configured. Add it to .env before running diarization.")

    session = store.load(session_id)
    transcript_json_path = session.transcript_dir / "transcript.json"
    _existing_payload, segments = load_segments_from_transcript_json(transcript_json_path)
    session_audio_path = ensure_session_audio_file(session)

    console.print(f"Running speaker diarization for session {session.session_id}")
    console.print(f"Using audio: {session_audio_path.name}")
    diarization_turns = diarize_session_audio(session_audio_path, hf_token=settings.hf_token)
    diarized_segments = assign_speakers_to_segments(segments, diarization_turns)

    artifacts = write_transcript_artifacts(
        session=session,
        settings=settings,
        segments=diarized_segments,
        diarization_turns=diarization_turns,
        diarization_error=None,
    )
    failed_chunks = [chunk for chunk in session.chunks if chunk.status == "failed"]
    incomplete_chunks = [chunk for chunk in session.chunks if chunk.status != "transcribed"]
    final_status = "partial_transcription" if failed_chunks or incomplete_chunks else "transcribed"
    summary = {
        "status": final_status,
        "model": settings.whisper_model,
        "device": settings.whisper_device,
        "compute_type": settings.whisper_compute_type,
        "task": settings.whisper_task,
        "diarization_model": "pyannote/speaker-diarization-3.1",
        "diarization_error": None,
        "chunk_count": len(session.chunks),
        "successful_chunk_count": sum(1 for chunk in session.chunks if chunk.status == "transcribed"),
        "failed_chunks": [{k: v for k, v in chunk.to_dict().items() if k != "started_at"} for chunk in failed_chunks],
        "artifacts": {
            "transcript_txt": str(artifacts[0].relative_to(session.root_dir)),
            "transcript_json": str(artifacts[1].relative_to(session.root_dir)),
            "segments_jsonl": str(artifacts[2].relative_to(session.root_dir)),
            "transcript_srt": str(artifacts[3].relative_to(session.root_dir)),
            "qa_input_json": str(artifacts[4].relative_to(session.root_dir)),
        },
    }
    session = store.update_transcription(session.session_id, status=final_status, payload=summary)
    console.print(f"Diarization complete. status={final_status}")
    return session


def process_session_transcription(
    *,
    store: SessionStore,
    session_id: str,
    settings: Settings,
    console: Console,
) -> SessionMetadata:
    ffmpeg_binary = ensure_command("ffmpeg", "brew install ffmpeg")
    session = store.load(session_id)
    if not session.chunks:
        raise SetupError(f"Session '{session_id}' has no raw audio chunks to process.")

    whisper_model = _load_whisper_model(
        settings.whisper_model,
        device=settings.whisper_device,
        compute_type=settings.whisper_compute_type,
    )
    normalized_dir = ensure_directory(session.transcript_dir / "normalized")

    chunk_results: list[ChunkProcessingResult] = []
    all_segments: list[TranscriptSegment] = []
    used_channel_split = False

    for chunk in session.chunks:
        raw_path = session.root_dir / chunk.relative_path
        normalized_path = normalized_dir / chunk.filename
        console.print(f"Normalizing and transcribing {chunk.filename}")
        try:
            chunk.normalized_relative_path = str(normalized_path.relative_to(session.root_dir))
            chunk.channel_relative_paths = {}
            selected_channel = normalize_chunk(ffmpeg_binary, input_path=raw_path, output_path=normalized_path)
            if selected_channel is not None:
                console.print(f"  Preserved input channel {selected_channel + 1} during mono normalization")

            channel_paths: dict[int, Path] = {}
            if chunk.channels > 1:
                active_channels = choose_active_transcription_channels(raw_path)
                if active_channels:
                    used_channel_split = True
                    channel_dir = ensure_directory(normalized_dir / "channels")
                    channel_segments: list[TranscriptSegment] = []
                    labels = [speaker_label_for_channel(channel_index) for channel_index in active_channels]
                    console.print(
                        "  Channel-separated transcription: "
                        + ", ".join(
                            f"ch{channel_index + 1}={label}"
                            for channel_index, label in zip(active_channels, labels, strict=False)
                        )
                    )
                    for channel_index in active_channels:
                        channel_output = channel_dir / f"{Path(chunk.filename).stem}_ch{channel_index + 1:02d}.wav"
                        normalize_chunk_channel(
                            ffmpeg_binary,
                            input_path=raw_path,
                            output_path=channel_output,
                            channel_index=channel_index,
                        )
                        channel_paths[channel_index] = channel_output
                        chunk.channel_relative_paths[str(channel_index + 1)] = str(
                            channel_output.relative_to(session.root_dir)
                        )
                        transcribed = transcribe_normalized_chunk(
                            whisper_model,
                            chunk,
                            channel_output,
                            task=settings.whisper_task,
                            segment_suffix=f"ch{channel_index + 1:02d}",
                        )
                        channel_segments.extend(
                            label_transcript_segments(
                                transcribed,
                                speaker=speaker_label_for_channel(channel_index),
                            )
                        )
                    segments = sorted(
                        channel_segments,
                        key=lambda item: (item.start, item.end, item.speaker or ""),
                    )
                else:
                    segments = transcribe_normalized_chunk(
                        whisper_model,
                        chunk,
                        normalized_path,
                        task=settings.whisper_task,
                    )
            else:
                segments = transcribe_normalized_chunk(
                    whisper_model,
                    chunk,
                    normalized_path,
                    task=settings.whisper_task,
                )
            chunk.status = "transcribed"
            chunk.error = None
            chunk_results.append(
                ChunkProcessingResult(
                    chunk=chunk,
                    segments=segments,
                    normalized_path=normalized_path,
                    channel_paths=channel_paths or None,
                )
            )
            all_segments.extend(segments)
        except Exception as exc:  # noqa: BLE001
            chunk.status = "failed"
            chunk.error = str(exc)
            chunk_results.append(
                ChunkProcessingResult(
                    chunk=chunk,
                    segments=[],
                    normalized_path=normalized_path if normalized_path.exists() else None,
                    channel_paths=None,
                    error=str(exc),
                )
            )
            console.print(f"Failed to process {chunk.filename}: {exc}")
        finally:
            store.update_chunk(session.session_id, chunk)

    successful_paths = [result.normalized_path for result in chunk_results if result.normalized_path is not None]
    diarization_turns: list[DiarizationTurn] = []
    diarization_error = None
    if successful_paths:
        session_audio_path = normalized_dir / "session_audio.wav"
        try:
            concatenate_normalized_audio(successful_paths, session_audio_path)
            if used_channel_split:
                all_segments = [
                    TranscriptSegment(
                        segment_id=segment.segment_id,
                        chunk_id=segment.chunk_id,
                        start=segment.start,
                        end=segment.end,
                        text=segment.text,
                        speaker=segment.speaker or "UNKNOWN",
                        confidence=segment.confidence,
                    )
                    for segment in sorted(all_segments, key=lambda item: (item.start, item.end, item.speaker or ""))
                ]
            elif settings.hf_token:
                diarization_turns = diarize_session_audio(session_audio_path, hf_token=settings.hf_token)
                all_segments = assign_speakers_to_segments(
                    sorted(all_segments, key=lambda item: item.start),
                    diarization_turns,
                )
            else:
                diarization_error = "HF_TOKEN not configured; skipped speaker diarization."
                all_segments = [
                    TranscriptSegment(
                        segment_id=segment.segment_id,
                        chunk_id=segment.chunk_id,
                        start=segment.start,
                        end=segment.end,
                        text=segment.text,
                        speaker=segment.speaker or "UNKNOWN",
                        confidence=segment.confidence,
                    )
                    for segment in sorted(all_segments, key=lambda item: item.start)
                ]
        except Exception as exc:  # noqa: BLE001
            diarization_error = str(exc)
            console.print(f"Speaker diarization failed: {exc}")
            all_segments = [
                TranscriptSegment(
                    segment_id=segment.segment_id,
                    chunk_id=segment.chunk_id,
                    start=segment.start,
                    end=segment.end,
                    text=segment.text,
                    speaker=segment.speaker or "UNKNOWN",
                    confidence=segment.confidence,
                )
                for segment in sorted(all_segments, key=lambda item: item.start)
            ]
    else:
        console.print("No chunks were successfully transcribed; skipping diarization.")

    turns = group_conversation_turns(all_segments)
    transcript_txt_path = session.transcript_dir / "transcript.txt"
    transcript_srt_path = session.transcript_dir / "transcript.srt"
    transcript_json_path = session.transcript_dir / "transcript.json"
    segments_jsonl_path = session.transcript_dir / "segments.jsonl"
    qa_input_path = session.analysis_dir / "qa_input.json"

    transcript_txt_path.write_text(render_plain_text(all_segments), encoding="utf-8")
    transcript_srt_path.write_text(render_srt(all_segments), encoding="utf-8")
    write_segments_jsonl(segments_jsonl_path, all_segments)

    chunk_inventory = []
    for result in chunk_results:
        item = result.chunk.to_dict()
        item["normalized_relative_path"] = (
            str(result.normalized_path.relative_to(session.root_dir)) if result.normalized_path is not None else None
        )
        chunk_inventory.append(item)

    failed_chunks = [result for result in chunk_results if result.error]
    final_status = "partial_transcription" if failed_chunks or diarization_error else "transcribed"
    speakers = sorted({segment.speaker for segment in all_segments if segment.speaker})
    transcript_payload = {
        "session": {
            "session_id": session.session_id,
            "session_name": session.session_name,
            "status": final_status,
            "audio_device": session.audio_device,
            "sample_rate": session.sample_rate,
            "channels": session.channels,
            "chunk_seconds": session.chunk_seconds,
        },
        "transcription": {
            "model": settings.whisper_model,
            "compute_type": settings.whisper_compute_type,
            "device": settings.whisper_device,
            "task": settings.whisper_task,
            "speaker_attribution": "channel_separated" if used_channel_split else "pyannote",
            "diarization_model": None if used_channel_split else "pyannote/speaker-diarization-3.1",
            "diarization_error": diarization_error,
            "chunk_errors": [result.error for result in chunk_results if result.error],
        },
        "chunks": chunk_inventory,
        "diarization_turns": [turn.to_dict() for turn in diarization_turns],
        "speakers": speakers,
        "segments": [segment.to_dict() for segment in all_segments],
    }
    write_json(transcript_json_path, transcript_payload)
    write_json(
        qa_input_path,
        {
            "session_id": session.session_id,
            "session_name": session.session_name,
            "turns": [turn.to_dict() for turn in turns],
        },
    )

    transcription_summary = {
        "status": final_status,
        "model": settings.whisper_model,
        "device": settings.whisper_device,
        "compute_type": settings.whisper_compute_type,
        "task": settings.whisper_task,
        "speaker_attribution": "channel_separated" if used_channel_split else "pyannote",
        "diarization_model": None if used_channel_split else "pyannote/speaker-diarization-3.1",
        "diarization_error": diarization_error,
        "chunk_count": len(chunk_results),
        "successful_chunk_count": len(chunk_results) - len(failed_chunks),
        "failed_chunks": [{k: v for k, v in result.chunk.to_dict().items() if k != "started_at"} for result in failed_chunks],
        "artifacts": {
            "transcript_txt": str(transcript_txt_path.relative_to(session.root_dir)),
            "transcript_json": str(transcript_json_path.relative_to(session.root_dir)),
            "segments_jsonl": str(segments_jsonl_path.relative_to(session.root_dir)),
            "transcript_srt": str(transcript_srt_path.relative_to(session.root_dir)),
            "qa_input_json": str(qa_input_path.relative_to(session.root_dir)),
        },
    }
    session = store.update_transcription(session.session_id, status=final_status, payload=transcription_summary)
    console.print(
        f"Transcript complete. status={final_status} | chunks_ok={transcription_summary['successful_chunk_count']}/{transcription_summary['chunk_count']}"
    )
    return session
