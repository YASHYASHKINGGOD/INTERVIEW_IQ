# InterviewIQ

Mac desktop app that records PM interviews, transcribes them via AssemblyAI, and generates structured feedback using an AI agent pipeline.

## Stack

- **Frontend**: Electron + React + TypeScript (`frontend/`)
- **Backend**: Python FastAPI server (`app/server.py`) — spawned automatically by Electron on port `37421`
- **Audio capture**: Swift ScreenCaptureKit helper (`capturer/`) for system audio + mic
- **AI pipeline**: Claude-based agent pipeline (`app/agents/`)

## Prerequisites

```bash
brew install python@3.11
```

Create the Python virtual environment:

```bash
/opt/homebrew/bin/python3.11 -m venv .venv
source .venv/bin/activate
pip install -e .
```

Install frontend dependencies:

```bash
cd frontend && npm install
```

Copy `.env.example` to `.env` and fill in your keys:

```bash
cp .env.example .env
```

Required keys in `.env`:

```
ANTHROPIC_API_KEY=...
ASSEMBLYAI_API_KEY=...
```

## Run

```bash
cd frontend
npm run dev
```

Electron opens a window and automatically starts the Python server in the background. That's it.

## Build a distributable .app

```bash
cd frontend
npm run package:mac
```

The `.dmg` is written to `frontend/dist/`.

## Project layout

```
app/                  Python backend
  agents/             AI feedback pipeline (segmentation, analysis, aggregation)
  server.py           FastAPI server (port 37421)
  assemblyai_v2.py    AssemblyAI transcription + diarization
  recording.py        Mic recording via sounddevice
  session_store.py    Session persistence
  config.py           Settings loader (.env)
  models.py           Shared data models

capturer/             Swift ScreenCaptureKit helper (system audio + mic → stereo WAV)

frontend/             Electron + React app
  src/main/           Electron main process
  src/preload/        Preload bridge
  src/renderer/src/   React UI (screens: Home, NewInterview, Recording, Processing, Report, History)

scripts/              Dev/debug utilities
sessions/             Recorded sessions (gitignored)
tests/                Unit tests
```

Files prefixed `old_` are from the original Whisper + pyannote pipeline (superseded by AssemblyAI).

## Sessions layout

```
sessions/<session_id>/
  raw/
    screencapture.wav     stereo WAV from Swift capturer (mic L + system audio R)
    chunk_*.wav           fallback mic chunks (sounddevice)
  assemblyai_v2/
    response_original.json
    transcript_original.txt
  interviewiq_context.json  role, company, JD, resume
  interviewiq_report.json   structured feedback report
  session.json
```

## Tests

```bash
python -m pytest tests/
```
