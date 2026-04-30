# CODEX Technical Notes

## Scope

This document is the technical reference for the current implementation of **Interview Transcript Builder**.

It covers:

- runtime constraints
- dependencies
- configuration
- code structure
- session and artifact schemas
- processing flow
- UI surface
- testing
- known technical limitations

## Runtime Requirements

### Operating system

- macOS only

The runtime is guarded by `app.environment.ensure_macos()`.

### Python

- supported: `>=3.11,<3.13`
- not supported: Python `3.14`

The runtime is guarded by `app.environment.ensure_supported_python()`.

### System dependencies

- `ffmpeg`
- `BlackHole 2ch` for the intended macOS capture setup

Recommended setup from the repo:

```bash
brew install python@3.11 ffmpeg blackhole-2ch
```

### Python dependencies

Defined in `pyproject.toml`:

- `faster-whisper>=1.1.1,<2.0.0`
- `pyannote.audio>=3.3.2,<4.0.0`
- `python-dotenv>=1.0.1,<2.0.0`
- `sounddevice>=0.4.7,<1.0.0`
- `typer>=0.12.3,<1.0.0`
- `rich>=13.7.1,<14.0.0`
- `pydantic>=2.7.1,<3.0.0`

Dev dependency:

- `pytest>=8.3.0,<9.0.0`

Note: the code currently uses `argparse`, not `typer`, for the CLI even though `typer` is listed as a dependency.

AssemblyAI v2 uses the standard library `urllib` client and expects an `ASSEMBLYAI_API_KEY` in `.env` or the shell environment. It is intentionally isolated from the default local transcription flow.

## Configuration

Settings are loaded by `app.config.load_settings()` from environment variables and optional `.env`.

Supported variables from `.env.example`:

- `HF_TOKEN`
- `INTERVIEW_DEVICE`
- `WHISPER_MODEL`
- `WHISPER_DEVICE`
- `WHISPER_COMPUTE_TYPE`
- `WHISPER_TASK`
- `SESSIONS_DIR`
- `CHUNK_SECONDS`

Defaults:

- `WHISPER_MODEL=small`
- `WHISPER_DEVICE=cpu`
- `WHISPER_COMPUTE_TYPE=int8`
- `WHISPER_TASK=translate`
- `SESSIONS_DIR=./sessions`
- `CHUNK_SECONDS=60`

Behavior notes:

- `WHISPER_TASK` is normalized to either `translate` or `transcribe`; invalid values fall back to `translate`.
- `SESSIONS_DIR` may be relative or absolute.
- `.env` loading falls back to a manual parser if `python-dotenv` is not installed.

## Entry Points

### Python module entry

`app/__main__.py` forwards to `app.cli.main()`.

Run patterns:

```bash
python -m app inspect-devices
python -m app record --session-name company-name --device "Aggregate Device"
python -m app transcribe --session 20260403_083055_interview-20260403-1400
python -m app ui
python scripts/test_assemblyai_v2.py transcribe --session 20260403_083055_interview-20260403-1400
python scripts/test_assemblyai_v2.py translate --session 20260403_083055_interview-20260403-1400
```

### Installed script

`pyproject.toml` exposes:

```text
interview-builder = app.cli:main
```

## CLI Surface

Defined in `app/cli.py`.

Commands:

- `inspect-devices`
- `record`
- `transcribe`
- `ui`

Shared option:

- `--project-root` defaults to `.`

Command-specific options:

### `inspect-devices`

- lists available input devices

### `record`

- `--session-name` required
- `--device`
- `--chunk-seconds`
- `--sample-rate`
- `--channels`

### `transcribe`

- `--session` required

### `ui`

- `--host` default `127.0.0.1`
- `--port` default `8765`

## Module Map

### `app/config.py`

- loads `.env`
- resolves settings
- normalizes Whisper task mode

### `app/environment.py`

- runtime setup checks
- Python version guard
- macOS guard
- required command lookup
- Hugging Face token validation helpers

### `app/console.py`

- small console wrapper
- uses `rich` if available and enabled
- falls back to plain `print()`

### `app/models.py`

Core dataclasses:

- `ChunkMetadata`
- `SessionMetadata`
- `TranscriptSegment`
- `DiarizationTurn`
- `ConversationTurn`

### `app/session_store.py`

- creates session directories
- persists `session.json`
- appends and updates chunk records
- marks recording completion or failure
- stores transcription summaries back into session metadata

### `app/recording.py`

- loads `sounddevice`
- lists and resolves input devices
- determines sample rate and channel count
- records raw audio into chunked WAV files
- persists chunk metadata incrementally

### `app/transcription.py`

- normalizes chunk audio with `ffmpeg`
- preserves a mixed mono playback file for each chunk
- splits multichannel chunks into per-channel mono files for transcription
- loads `faster-whisper`
- patches `huggingface_hub` and `torchaudio` compatibility for pyannote
- runs transcription
- concatenates normalized audio
- runs speaker diarization
- assigns speakers to segments
- generates transcript and analysis artifacts

### `app/ui.py`

- serves a local `ThreadingHTTPServer`
- ships the complete HTML/CSS/JS inline
- manages recording/transcription worker threads through `WorkflowController`
- exposes status, control, and file-serving endpoints

### `app/utils.py`

- UTC timestamp helpers
- ISO-8601 serialization
- slug generation
- directory creation
- text formatting helpers for transcript output
- JSON writing with dataclass and `Path` support

### `scripts/test_transcribe_session.py`

- debugging utility for replaying transcription on an existing session
- can disable diarization with `--with-diarization` omitted
- prints channel levels and a transcript preview

## Recording Pipeline

Implemented in `app.recording.record_session()`.

Flow:

1. Resolve the input device by numeric index or case-insensitive substring.
2. Determine effective sample rate and channel count.
3. Create a new session folder via `SessionStore.create_session()`.
4. Open `sounddevice.RawInputStream` with:
   - `dtype="int16"`
   - block size `4096`
5. Accumulate audio into fixed-duration chunks.
6. Write each chunk to `raw/chunk_XXXX.wav`.
7. Append chunk metadata into `session.json`.
8. On `Ctrl+C` or UI stop, mark the session as completed and preserve existing chunks.
9. On unhandled error, mark the session as incomplete and preserve already-saved chunks.

Important implementation detail:

- If the selected device exposes multiple input channels, the default behavior is to keep the full input width rather than collapsing early to mono. This is intentional for aggregate-device capture where microphone and loopback audio may live on different channels.

## Transcription Pipeline

Implemented in `app.transcription.process_session_transcription()`.

Flow:

1. Confirm `ffmpeg` is installed.
2. Load the session from `session.json`.
3. Fail early if the session has no chunks.
4. Load `faster-whisper` with configured model, device, and compute type.
5. For each raw chunk:
   - normalize with `ffmpeg`
   - write mixed normalized chunk to `transcript/normalized/`
   - if the raw chunk has multiple channels, extract audible channels into `transcript/normalized/channels/`
   - transcribe each extracted channel independently and merge them chronologically
   - otherwise transcribe the mixed normalized chunk directly
   - mark chunk as `transcribed` or `failed`
6. Concatenate all successful normalized chunks into `session_audio.wav`.
7. If channel-separated transcription was not used and `HF_TOKEN` exists:
   - run pyannote diarization on the session audio
   - assign best-overlap speaker labels to each transcript segment
8. If diarization is skipped or fails:
   - keep transcript segments
   - mark speakers as `UNKNOWN` where necessary
   - store a diarization error message
9. Write artifacts:
   - `transcript.txt`
   - `transcript.json`
   - `transcript.srt`
   - `segments.jsonl`
   - `analysis/qa_input.json`
10. Update `session.json` with a transcription summary and final status.

Final statuses:

- `transcribed`
- `partial_transcription`

`partial_transcription` is used when any chunk fails or diarization reports an error.

## Diarization Notes

`pyannote.audio` is loaded through `_load_pyannote_pipeline()`.

The implementation includes compatibility patches for:

- `huggingface_hub.hf_hub_download`
- `torchaudio.info`
- `torchaudio.load`
- `torchaudio.functional.resample`

These patches exist to keep pyannote usable across dependency mismatches in the local environment.

Gated model requirement:

- `pyannote/speaker-diarization-3.1`
- `pyannote/segmentation-3.0`

Without accepted access and a valid `HF_TOKEN`, diarization will be skipped or fail with a runtime message.

## Output Artifacts

### `session.json`

The canonical live session state file.

Contains:

- session identity
- root path
- timestamps
- overall status
- audio configuration
- chunk counter
- per-chunk metadata
- transcription summary payload

Observed statuses in code:

- `recording`
- `completed`
- `incomplete`
- `transcribed`
- `partial_transcription`

### Per-chunk metadata

Each chunk record includes:

- `chunk_id`
- `index`
- `filename`
- `relative_path`
- `started_at`
- `ended_at`
- `start_seconds`
- `end_seconds`
- `sample_rate`
- `channels`
- `frames`
- `status`
- `error`
- `normalized_relative_path`
- `channel_relative_paths`

### `transcript/transcript.txt`

- human-readable transcript
- each line is `[start - end] SPEAKER: text`

### `transcript/transcript.srt`

- SRT subtitle representation
- speaker label is prepended to the subtitle text

### `transcript/segments.jsonl`

- one JSON object per transcript segment

### `transcript/transcript.json`

Canonical machine-readable transcript payload.

Contains:

- session metadata summary
- transcription settings summary
- chunk inventory
- diarization turns
- speaker list
- ordered transcript segments

### `analysis/qa_input.json`

Reduced turn-based structure intended for downstream interview Q/A or critique workflows.

Contains:

- `session_id`
- `session_name`
- `turns`

## Channel Normalization Logic

The project keeps two normalization paths:

- mixed playback normalization for `transcript/normalized/chunk_XXXX.wav` and `session_audio.wav`
- channel-separated normalization for multichannel chunk transcription

Channel-separated transcription works like this:

- inspect per-channel RMS levels
- extract each audible channel into its own mono WAV
- label channel 1 as `MIC`, channel 2 as `SPEAKER`, and later channels as `CHANNEL_XX`
- merge channel transcripts by timestamp instead of diarizing the mixed mono conversation

Single-channel fallback still uses `choose_dominant_mono_channel()` when needed to avoid throwing away the active side during mono conversion.

All normalized WAV outputs use:

- sample rate `16000`
- channels `1`
- codec `pcm_s16le`

## UI Technical Surface

The local browser UI is served by `app.ui.start_ui_server()`.

Server type:

- `ThreadingHTTPServer`

Primary helper object:

- `WorkflowController`

Exposed routes:

- `GET /`
- `GET /api/status`
- `GET /api/file?session_id=...&relative_path=...`
- `POST /api/record/start`
- `POST /api/record/stop`
- `POST /api/transcribe/start`

UI behavior:

- keeps phase-based workflow state
- logs recent activity in memory
- runs record/transcribe work in background threads
- serves audio and transcript artifacts back into the browser
- chooses a default aggregate-like input device when possible

## Tests

The repo includes `unittest`-style tests under `tests/`.

Coverage currently focuses on:

- session directory creation and chunk counting
- recording settings behavior on aggregate devices
- channel-selection heuristics
- speaker assignment
- conversation-turn grouping
- SRT rendering
- UI helper behavior and debug payload construction

Recommended command from `README.md`:

```bash
python -m unittest discover -s tests
```

Because the project is macOS- and audio-model-dependent at runtime, the lightweight tests mainly avoid requiring live device access or real model execution.

## Current Repository Notes

- There is no `.git/` directory in the current workspace snapshot.
- The workspace already includes example sessions under `sessions/`.
- The project name in package metadata is `interview-transcript-builder`.
- The app description in package metadata is `Local macOS interview recorder, transcriber, and diarization pipeline.`

## Known Limitations

- macOS-only capture path
- no cloud storage or remote execution model
- no formal database; filesystem is the persistence layer
- UI is a single-file inline HTML implementation
- multilingual mixed speech can still produce noisy text even when translation mode is helpful
- feedback generation is outside the current shipped runtime; only transcript preparation artifacts are produced

## Recommended Change Discipline

When editing this repo:

- preserve the `sessions/` directory structure
- keep `session.json` backward compatible unless a migration is introduced
- avoid changing artifact filenames casually because the UI and downstream tooling expect them
- update `change_log.md` with an IST timestamp whenever code or docs change
