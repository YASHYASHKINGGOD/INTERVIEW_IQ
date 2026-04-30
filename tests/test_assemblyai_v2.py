from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from app.assemblyai_v2 import (
    format_utterance_line,
    load_original_payload,
    write_transcription_outputs,
    write_translation_outputs,
)


class AssemblyAIV2Tests(unittest.TestCase):
    def test_format_utterance_line_uses_translation_when_requested(self) -> None:
        utterance = {
            "start": 1_000,
            "end": 4_000,
            "speaker": "A",
            "text": "namaste",
            "translated_texts": {"en": "hello"},
        }

        rendered = format_utterance_line(utterance, translated_language="en")

        self.assertEqual(rendered, "[00:00:01 - 00:00:04] A: hello")

    def test_write_transcription_outputs_creates_original_artifacts(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            session_root = Path(temp_dir) / "session"
            payload = {
                "id": "tr_123",
                "status": "completed",
                "language_code": "hi",
                "utterances": [
                    {"start": 0, "end": 2_000, "speaker": "A", "text": "namaste"},
                    {"start": 2_000, "end": 4_000, "speaker": "B", "text": "hello"},
                ],
            }

            output_dir = write_transcription_outputs(session_root, payload)

            self.assertTrue((output_dir / "response_original.json").exists())
            self.assertTrue((output_dir / "transcript_original.txt").exists())
            self.assertTrue((output_dir / "utterances_original.jsonl").exists())
            summary = json.loads((output_dir / "summary.json").read_text(encoding="utf-8"))
            self.assertEqual(summary["transcript_id"], "tr_123")
            self.assertEqual(summary["translation_languages"], [])

    def test_write_translation_outputs_creates_english_and_bilingual_files(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            session_root = Path(temp_dir) / "session"
            original_payload = {
                "id": "tr_123",
                "utterances": [
                    {"start": 0, "end": 2_000, "speaker": "A", "text": "namaste"},
                    {"start": 2_000, "end": 4_000, "speaker": "B", "text": "hello"},
                ],
            }
            write_transcription_outputs(session_root, original_payload)
            translation_payload = {
                "utterances": [
                    {
                        "start": 0,
                        "end": 2_000,
                        "speaker": "A",
                        "text": "namaste",
                        "translated_texts": {"en": "hello"},
                    },
                    {
                        "start": 2_000,
                        "end": 4_000,
                        "speaker": "B",
                        "text": "hello",
                        "translated_texts": {"en": "hello"},
                    },
                ],
                "speech_understanding": {"response": {"translation": {"status": "success"}}},
                "translated_texts": {"en": "hello\nhello"},
            }

            output_dir = write_translation_outputs(
                session_root,
                original_payload=original_payload,
                translation_payload=translation_payload,
                target_language="en",
            )

            english_text = (output_dir / "transcript_english.txt").read_text(encoding="utf-8")
            bilingual_text = (output_dir / "transcript_bilingual.txt").read_text(encoding="utf-8")
            summary = json.loads((output_dir / "summary.json").read_text(encoding="utf-8"))

            self.assertIn("A: hello", english_text)
            self.assertIn("EN: hello", bilingual_text)
            self.assertEqual(summary["translation_status"], "success")
            self.assertEqual(summary["translation_languages"], ["en"])

    def test_load_original_payload_requires_existing_response(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            session_root = Path(temp_dir) / "session"

            with self.assertRaisesRegex(FileNotFoundError, "Run the v2 transcribe step first"):
                load_original_payload(session_root)


if __name__ == "__main__":
    unittest.main()
