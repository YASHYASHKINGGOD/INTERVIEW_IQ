from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from app.models import ChunkMetadata
from app.session_store import SessionStore
from app.ui import build_phase_copy, build_session_debug_payload, choose_default_device, latest_session_id
from app.utils import utc_now


class UiHelpersTests(unittest.TestCase):
    def test_choose_default_device_prefers_aggregate_match(self) -> None:
        devices = [
            {"name": "MacBook Air Microphone"},
            {"name": "Aggregate Device"},
        ]

        selected = choose_default_device(devices, None)
        self.assertEqual(selected, "Aggregate Device")

    def test_choose_default_device_honors_preferred_substring(self) -> None:
        devices = [
            {"name": "Interview Aggregate"},
            {"name": "MacBook Air Microphone"},
        ]

        selected = choose_default_device(devices, "aggregate")
        self.assertEqual(selected, "Interview Aggregate")

    def test_build_phase_copy_for_idle_mentions_listening(self) -> None:
        copy = build_phase_copy(
            phase="idle",
            current_session_id=None,
            selected_device="Aggregate Device",
            has_hf_token=False,
            last_error=None,
            last_transcription_status=None,
        )

        self.assertIn("Ready to listen", copy["phase_title"])
        self.assertIn("Start Listening + Recording", copy["next_detail"])

    def test_build_phase_copy_for_transcribing_mentions_hf_token(self) -> None:
        copy = build_phase_copy(
            phase="transcribing",
            current_session_id="session-1",
            selected_device="Aggregate Device",
            has_hf_token=False,
            last_error=None,
            last_transcription_status=None,
        )

        details = " ".join(item["detail"] for item in copy["checklist"])
        self.assertIn("HF_TOKEN is missing", details)

    def test_latest_session_id_returns_newest_session_folder(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            store = SessionStore(Path(temp_dir))
            first = store.create_session(
                session_name="First",
                audio_device="Aggregate Device",
                sample_rate=48_000,
                channels=3,
                chunk_seconds=60,
            )
            second = store.create_session(
                session_name="Second",
                audio_device="Aggregate Device",
                sample_rate=48_000,
                channels=3,
                chunk_seconds=60,
            )

            self.assertEqual(latest_session_id(Path(temp_dir)), second.session_id)
            self.assertNotEqual(first.session_id, second.session_id)

    def test_build_session_debug_payload_exposes_audio_and_transcript_artifacts(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            store = SessionStore(Path(temp_dir))
            session = store.create_session(
                session_name="Debug Session",
                audio_device="Aggregate Device",
                sample_rate=48_000,
                channels=3,
                chunk_seconds=60,
            )
            now = utc_now()
            chunk = ChunkMetadata(
                chunk_id="chunk_0001",
                index=1,
                filename="chunk_0001.wav",
                relative_path="raw/chunk_0001.wav",
                started_at=now,
                ended_at=now,
                start_seconds=0.0,
                end_seconds=10.0,
                sample_rate=48_000,
                channels=3,
                frames=480_000,
            )
            session = store.append_chunk(session.session_id, chunk)
            (session.root_dir / "raw" / "chunk_0001.wav").write_bytes(b"RIFFdebug")
            (session.transcript_dir / "transcript.txt").write_text("Hello transcript\n", encoding="utf-8")
            (session.transcript_dir / "transcript.json").write_text("{}", encoding="utf-8")
            payload = build_session_debug_payload(store, session.session_id)

            self.assertIsNotNone(payload)
            assert payload is not None
            self.assertEqual(payload["session_id"], session.session_id)
            self.assertEqual(len(payload["playback_items"]), 1)
            self.assertIn("chunk_0001.wav", payload["playback_items"][0]["url"])
            self.assertIn("Hello transcript", payload["transcript_text"])
            artifact_labels = {artifact["label"] for artifact in payload["artifacts"]}
            self.assertIn("Transcript TXT", artifact_labels)


if __name__ == "__main__":
    unittest.main()
