from __future__ import annotations

import tempfile
import unittest
import wave
from datetime import UTC, datetime
from pathlib import Path
from unittest import mock

import numpy as np

from app.models import ChunkMetadata, DiarizationTurn, TranscriptSegment
from app.transcription import (
    assign_speakers_to_segments,
    build_normalize_command,
    choose_active_transcription_channels,
    choose_dominant_mono_channel,
    diarize_session_audio,
    group_conversation_turns,
    label_transcript_segments,
    render_srt,
    speaker_label_for_channel,
    transcribe_normalized_chunk,
)


class TranscriptionHelpersTests(unittest.TestCase):
    def _write_wave(self, path: Path, data: np.ndarray, sample_rate: int = 48_000) -> None:
        with wave.open(str(path), "wb") as handle:
            handle.setnchannels(data.shape[1])
            handle.setsampwidth(2)
            handle.setframerate(sample_rate)
            handle.writeframes(data.astype(np.int16).tobytes())

    def _chunk(self) -> ChunkMetadata:
        started_at = datetime.now(UTC)
        return ChunkMetadata(
            chunk_id="chunk_0001",
            index=1,
            filename="chunk_0001.wav",
            relative_path="raw/chunk_0001.wav",
            started_at=started_at,
            ended_at=started_at,
            start_seconds=60.0,
            end_seconds=120.0,
            sample_rate=16_000,
            channels=1,
            frames=16_000,
        )

    def test_assign_speakers_uses_largest_overlap(self) -> None:
        segments = [
            TranscriptSegment(segment_id="seg1", chunk_id="chunk_0001", start=0.0, end=2.5, text="Hello"),
            TranscriptSegment(segment_id="seg2", chunk_id="chunk_0001", start=2.5, end=5.0, text="Hi"),
        ]
        turns = [
            DiarizationTurn(start=0.0, end=2.0, speaker="SPEAKER_00"),
            DiarizationTurn(start=2.0, end=5.0, speaker="SPEAKER_01"),
        ]

        assigned = assign_speakers_to_segments(segments, turns)
        self.assertEqual(assigned[0].speaker, "SPEAKER_00")
        self.assertEqual(assigned[1].speaker, "SPEAKER_01")

    def test_group_conversation_turns_merges_adjacent_speaker_segments(self) -> None:
        segments = [
            TranscriptSegment(segment_id="seg1", chunk_id="chunk_0001", start=0.0, end=1.0, text="First", speaker="SPEAKER_00"),
            TranscriptSegment(segment_id="seg2", chunk_id="chunk_0001", start=1.0, end=2.0, text="Second", speaker="SPEAKER_00"),
            TranscriptSegment(segment_id="seg3", chunk_id="chunk_0001", start=2.0, end=3.0, text="Third", speaker="SPEAKER_01"),
        ]

        turns = group_conversation_turns(segments)
        self.assertEqual(len(turns), 2)
        self.assertEqual(turns[0].text, "First Second")
        self.assertEqual(turns[1].speaker, "SPEAKER_01")

    def test_render_srt_includes_speaker_prefix(self) -> None:
        segments = [
            TranscriptSegment(segment_id="seg1", chunk_id="chunk_0001", start=0.0, end=1.5, text="Hello there", speaker="SPEAKER_00")
        ]

        rendered = render_srt(segments)
        self.assertIn("SPEAKER_00: Hello there", rendered)
        self.assertIn("00:00:00,000 --> 00:00:01,500", rendered)

    def test_choose_dominant_mono_channel_prefers_live_third_channel(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "aggregate.wav"
            samples = np.zeros((1_000, 3), dtype=np.int16)
            samples[:, 2] = 1_200
            self._write_wave(path, samples)

            self.assertEqual(choose_dominant_mono_channel(path), 2)

    def test_choose_dominant_mono_channel_ignores_balanced_stereo(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "stereo.wav"
            samples = np.zeros((1_000, 2), dtype=np.int16)
            samples[:, 0] = 900
            samples[:, 1] = 900
            self._write_wave(path, samples)

            self.assertIsNone(choose_dominant_mono_channel(path))

    def test_build_normalize_command_uses_pan_filter_for_selected_channel(self) -> None:
        command = build_normalize_command(
            "ffmpeg",
            input_path=Path("input.wav"),
            output_path=Path("output.wav"),
            selected_channel=2,
        )

        self.assertIn("-filter:a", command)
        self.assertIn("pan=mono|c0=c2", command)

    def test_choose_active_transcription_channels_returns_audible_channels(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "aggregate.wav"
            samples = np.zeros((1_000, 3), dtype=np.int16)
            samples[:, 0] = 900
            samples[:, 2] = 1_200
            self._write_wave(path, samples)

            self.assertEqual(choose_active_transcription_channels(path), [0, 2])

    def test_speaker_label_for_channel_uses_mic_and_speaker_for_first_two_channels(self) -> None:
        self.assertEqual(speaker_label_for_channel(0), "MIC")
        self.assertEqual(speaker_label_for_channel(1), "SPEAKER")
        self.assertEqual(speaker_label_for_channel(2), "CHANNEL_03")

    def test_transcribe_normalized_chunk_passes_translate_task(self) -> None:
        class FakeSegment:
            start = 0.5
            end = 2.0
            text = " Hello there "
            avg_logprob = -0.25

        class FakeModel:
            def __init__(self) -> None:
                self.calls: list[tuple[str, dict[str, object]]] = []

            def transcribe(self, path: str, **kwargs):
                self.calls.append((path, kwargs))
                return [FakeSegment()], object()

        model = FakeModel()
        chunk = self._chunk()

        segments = transcribe_normalized_chunk(
            model,
            chunk,
            Path("normalized.wav"),
            task="translate",
        )

        self.assertEqual(model.calls[0][1]["task"], "translate")
        self.assertEqual(segments[0].start, 60.5)
        self.assertEqual(segments[0].end, 62.0)
        self.assertEqual(segments[0].text, "Hello there")
        self.assertEqual(segments[0].confidence, -0.25)

    def test_label_transcript_segments_overrides_speaker(self) -> None:
        segments = [
            TranscriptSegment(segment_id="seg1", chunk_id="chunk_0001", start=0.0, end=1.0, text="Hello", speaker=None),
        ]

        labeled = label_transcript_segments(segments, speaker="MIC")

        self.assertEqual(labeled[0].speaker, "MIC")
        self.assertEqual(labeled[0].text, "Hello")

    def test_diarize_session_audio_rewrites_missing_model_error(self) -> None:
        class BrokenPipeline:
            def __call__(self, _path: str):
                raise AttributeError("'NoneType' object has no attribute 'eval'")

        with mock.patch("app.transcription._load_pyannote_pipeline", return_value=BrokenPipeline()):
            with self.assertRaisesRegex(RuntimeError, "pyannote/segmentation-3.0"):
                diarize_session_audio(Path("session_audio.wav"), hf_token="hf_example")


if __name__ == "__main__":
    unittest.main()
