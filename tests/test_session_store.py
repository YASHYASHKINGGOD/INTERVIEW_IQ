from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from app.models import ChunkMetadata
from app.session_store import SessionStore
from app.utils import utc_now


class SessionStoreTests(unittest.TestCase):
    def test_create_session_builds_expected_directories(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            store = SessionStore(Path(temp_dir))
            session = store.create_session(
                session_name="Example Interview",
                audio_device="Aggregate Device",
                sample_rate=48_000,
                channels=2,
                chunk_seconds=60,
            )

            self.assertTrue(session.root_dir.exists())
            self.assertTrue(session.raw_dir.exists())
            self.assertTrue(session.transcript_dir.exists())
            self.assertTrue(session.analysis_dir.exists())
            self.assertTrue(session.session_json_path.exists())

    def test_append_chunk_updates_chunk_counter(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            store = SessionStore(Path(temp_dir))
            session = store.create_session(
                session_name="Example Interview",
                audio_device="Aggregate Device",
                sample_rate=48_000,
                channels=2,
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
                end_seconds=60.0,
                sample_rate=48_000,
                channels=2,
                frames=2_880_000,
            )

            loaded = store.append_chunk(session.session_id, chunk)
            self.assertEqual(loaded.chunk_counter, 1)
            self.assertEqual(len(loaded.chunks), 1)

    def test_chunk_channel_relative_paths_round_trip_through_session_json(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            store = SessionStore(Path(temp_dir))
            session = store.create_session(
                session_name="Example Interview",
                audio_device="Aggregate Device",
                sample_rate=48_000,
                channels=2,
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
                end_seconds=60.0,
                sample_rate=48_000,
                channels=2,
                frames=2_880_000,
                normalized_relative_path="transcript/normalized/chunk_0001.wav",
                channel_relative_paths={
                    "1": "transcript/normalized/channels/chunk_0001_ch01.wav",
                    "2": "transcript/normalized/channels/chunk_0001_ch02.wav",
                },
            )

            store.append_chunk(session.session_id, chunk)
            loaded = store.load(session.session_id)

            self.assertEqual(
                loaded.chunks[0].channel_relative_paths,
                {
                    "1": "transcript/normalized/channels/chunk_0001_ch01.wav",
                    "2": "transcript/normalized/channels/chunk_0001_ch02.wav",
                },
            )


if __name__ == "__main__":
    unittest.main()
