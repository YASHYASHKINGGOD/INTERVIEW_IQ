# AGENTS.md — InterviewIQ Decision Log

This file is the canonical reference for agents and engineers working in this workspace.
It documents every significant product, architecture, and design decision with reasoning.
Update this file whenever a decision is made or changed.

---

## Part 0 — Workspace Layout

```
/
├── app/                     # Python backend (FastAPI server + agent pipeline)
│   ├── server.py            # FastAPI app — sessions API + audio streaming
│   ├── agents/              # 7-agent pipeline: segmentation → classification → specialists → aggregator
│   ├── assemblyai_v2.py     # AssemblyAI transcription + diarization
│   ├── session_store.py     # SQLite session management
│   └── old_*.py             # Superseded Whisper/pyannote files — do not modify or use
├── capturer/                # Swift ScreenCaptureKit binary for system audio + mic capture
├── sessions/                # Recorded audio sessions — do not delete
├── frontend/                # InterviewIQ Electron + React + TypeScript desktop app
│   └── src/renderer/src/
│       ├── screens/         # Home.tsx, Report.tsx, History.tsx, NewInterview.tsx, Processing.tsx
│       ├── components/      # TopNav.tsx, shared UI
│       └── styles/          # global.css — full design system
├── InterviewIQ_PRD.md       # Product requirements document (source of truth for product spec)
├── Agents.md                # This file — all decisions
├── CODEX.md                 # Technical architecture notes
├── change_log.md            # Running record of edits made in this workspace
└── README.md                # Setup and run instructions
```

---

## Part 1 — Product Decisions

### PD-01: Post-game analysis, not live coaching
**Decision:** InterviewIQ analyses completed interviews, not live ones.
**Reason:** Live coaching adds UI complexity, is distracting during the interview, and is technically harder to get right. The highest-value feedback loop is post-game analysis — review what actually happened, not simulated practice.
**Implication:** No real-time transcription, no live hints, no live scoring. All analysis runs after Stop Recording is tapped.

### PD-02: PM-only in v1
**Decision:** MVP covers Product Manager interview roles only.
**Reason:** PM interviews have well-defined question types (resume, behavioural, product case) and established evaluation frameworks (STAR, CUSCM). Starting with one role allows deep, accurate specialist prompts.
**Implication:** Engineering, Design, Data roles are v2. All agent prompts assume PM context.

### PD-03: No Google SSO in v1
**Decision:** Authentication (Google SSO via Supabase) is removed from the first iteration.
**Reason:** Reduces onboarding friction for initial build and beta testing. Local SQLite is sufficient for single-user MVP.
**Implication:** No cloud sync in v1. All data stored locally. User accounts and multi-device sync are v2.

### PD-04: No file upload flow in v1
**Decision:** The "upload an existing audio file" fallback (.mp3/.mp4/.wav/.m4a) is removed from the first iteration.
**Reason:** Keeps v1 surface area minimal. The primary flow (record → stop → process) is the only path in v1. File upload adds edge case handling (format validation, duration checks, silence detection) that is not worth the complexity at this stage.
**Implication:** Users must use in-app recording. Upload and macOS 12 fallback are v2.

### PD-05: Question-level feedback is the core unit
**Decision:** Every piece of feedback is anchored to a specific interview question (thread), not the interview as a whole.
**Reason:** Vague overall scores don't help candidates improve. Knowing "your metrics answer scored 48 because you listed 8 metrics without prioritising" is actionable. General summaries are secondary only.
**Implication:** The entire pipeline is organised around detecting, classifying, and evaluating individual question threads.

### PD-06: Candidate Questions are evaluated, not ignored
**Decision:** "Do you have any questions for us?" is treated as a distinct evaluable thread.
**Reason:** The questions a PM asks reveal strategic thinking, company research, and maturity. Weak or absent questions are a meaningful negative signal that candidates rarely get feedback on.
**Implication:** Segmentation agent must not treat this exchange as small talk. Candidate Questions Specialist always runs when this thread is detected.

---

## Part 2 — Architecture Decisions

### AD-01: ScreenCaptureKit replaces BlackHole
**Decision:** System audio capture uses Apple's ScreenCaptureKit framework via a bundled Swift binary (`capturer`).
**Reason:** BlackHole requires installing a kernel audio driver, manually rerouting system audio, and restarting the Mac — 4–6 friction steps. ScreenCaptureKit requires one system permission prompt (identical to Loom/Zoom) and zero installation.
**Implication:** macOS 13 Ventura minimum for full capture. Swift binary bundled inside Electron app, spawned as child process from Python.

### AD-02: No orchestration framework — plain asyncio
**Decision:** The agent pipeline uses Python `asyncio.gather()` directly. No LangChain, LangGraph, AutoGen, or similar.
**Reason:** Frameworks add abstraction overhead and opaque failure modes. The pipeline is a fixed DAG: segmentation → classification → parallel specialists → aggregation. Dynamic agent routing is not needed.
**Implication:** Every agent is a Python async function. Retry logic, timeouts, and error handling implemented explicitly per agent.

### AD-03: Aggregator never sees the raw transcript
**Decision:** Agent 7 (Aggregator) receives only structured JSON outputs from specialist agents — never the original transcript.
**Reason:** Passing a full 45-minute transcript to the aggregator introduces long-context hallucination risk and inflates token cost with no benefit. Specialists have already extracted all relevant signal.
**Implication:** Specialist output schemas must be complete enough for the aggregator to synthesise accurately without re-reading source material.

### AD-04: LLM provider is swappable
**Decision:** LLM calls are routed via env var (`INTERVIEWER_LLM=claude` or `openai`). Default is Claude.
**Reason:** Reduces vendor lock-in, enables A/B testing on feedback quality.
**Implication:** All prompts must produce equivalent structured JSON regardless of provider.

### AD-05: Two model tiers — lightweight for structure, full for reasoning
**Decision:** Segmentation and Classifier agents use lightweight models (claude-3-5-haiku or gpt-4o-mini). Specialist and Aggregator agents use full models (claude-sonnet or gpt-4o).
**Reason:** Segmentation and classification are structural extraction tasks — cheap models are sufficient. Specialist feedback requires deep reasoning.
**Implication:** Cost is concentrated in the specialist layer. A 45-min interview with 6 questions runs 6 specialist calls + 1 aggregator call on full models.

### AD-06: AssemblyAI for transcription and diarization
**Decision:** Audio is sent to AssemblyAI for both transcription and speaker diarization in a single API call.
**Reason:** Free tier provides 100 hours/month. Single-call transcript + diarization is simpler than local Whisper + separate diarization model.
**Implication:** Internet required for processing. Free tier exhaustion surfaces a clear in-app error.

### AD-07: SQLite for local storage
**Decision:** All interview data, transcripts, threads, feedback, and reports persisted in local SQLite via SQLAlchemy.
**Reason:** Local-first, zero server cost, works offline after processing, supports history queries.
**Implication:** Cloud sync (Supabase) is v2. Data is tied to the user's Mac in v1.

### AD-08: Electron + React + TypeScript for the desktop shell
**Decision:** Frontend is Electron 28 + React + TypeScript, built with electron-vite.
**Reason:** Electron allows native macOS features (ScreenCaptureKit permission, tray icon, window vibrancy) while using the web stack for UI. electron-vite gives fast HMR + clean main/preload/renderer separation.
**Implication:** macOS-only in v1. Renderer is a standard React SPA using React Router with hash routing (required for Electron `loadFile`).

### AD-09: IPC bridge via contextBridge
**Decision:** All renderer ↔ main process communication uses `contextBridge.exposeInMainWorld()` with typed handlers.
**Reason:** `nodeIntegration: false` + `contextIsolation: true` is the secure Electron default. Direct Node.js access from the renderer is disallowed.
**Implication:** Every IPC call must be declared in `src/preload/index.ts` before the renderer can use it. The global `window.api` type must be declared in a `.d.ts` file.

### AD-10: FastAPI backend auto-spawned by Electron on port 37421
**Decision:** `app/server.py` is a FastAPI app spawned by the Electron main process as a child process. Frontend communicates with it via `http://127.0.0.1:37421`.
**Reason:** Keeps Python AI/data logic completely separate from the Electron renderer. IPC bridge (`window.api`) routes to the FastAPI REST layer for session data; audio is streamed directly via HTTP range requests.
**Implication:** Backend must be running before any API call. Electron main process is responsible for lifecycle management. Audio endpoint at `/api/audio/{session_id}` supports HTTP range requests for seekable playback.

### AD-11: File upload enabled in v1 (PD-04 superseded)
**Decision:** PD-04 is reversed — the New Interview screen supports both in-app recording and uploading existing audio files (.mp3/.mp4/.wav/.m4a).
**Reason:** User testing showed upload is a critical workflow (post-interview upload). The technical complexity was lower than anticipated.
**Implication:** PD-04 is no longer in force. Upload flow lives in `NewInterview.tsx`.

---

## Part 3 — Design Decisions

### DD-01: Design system — InterviewIQ Design Handoff (April 2026)
**Decision:** The UI follows the design implemented from the Claude Design handoff bundle (`InterviewIQ.html`). Previous DM Sans / gray palette is superseded.

**Typography**
| Role | Font | Size |
|------|------|------|
| Display headings | Fraunces (variable serif, `--font-serif`) | 32–42px |
| Body / UI | Inter (`--font-sans`) | 13–15px |
| Monospace / data | JetBrains Mono (`--font-mono`) | 12–13px |
| Eyebrow labels | Inter, uppercase, letter-spacing 0.08em | 10–11px |

**Colour tokens (CSS custom properties)**
| Token | Value | Use |
|-------|-------|-----|
| `--paper` | #F4F7FC | Page background |
| `--paper-2` | #EAF0FB | Secondary background |
| `--card` | #FFFFFF | Card surface |
| `--ink` | #0D1829 | Primary text |
| `--ink-2` | #3A4A5C | Secondary text |
| `--muted` | #7A8A9A | Muted text |
| `--faint` | #B0BEC8 | Faint / placeholder |
| `--line` | #E0E8F0 | Borders |
| `--accent` | #2F5BD8 | Blue accent (primary action) |
| `--strong` | #1A8C5B | Strong/green |
| `--needs` | #C97A10 | Needs work/amber |
| `--weak` | #C43B3B | Weak/red |

**Background gradient:** `radial-gradient(ellipse 80% 60% at 50% 0%, rgba(47,91,216,0.10)...) linear-gradient(180deg, #EAF0FB 0%, #F4F7FC 38%, #FFFFFF 100%)`

**Score scale:** 0–100. Badges: Strong (≥80), Good (≥65), Needs work (≥45), Weak (<45). Backend 1–4 scale converted via `((v-1)/3)*100`.

**Layout:** max-width 960px, `page-inner` with 40px horizontal padding.

### DD-02: Light theme, horizontal top navigation
**Decision:** UI is light-themed. Navigation is a horizontal top bar (`<TopNav>`) with ✳ logo, nav links, `⌘ K` kbd hint, and avatar initials. No sidebar.
**Implication:** All screens use `<TopNav>`. Layout is flex-column: TopNav fixed at top, scrollable content below.

### DD-03: Score rings
**Decision:** Per-question score displayed as a number (0–100) inside a coloured ring. Score ring colour:
- ≥80 → green (Strong)
- ≥65 → blue/accent (Good)
- ≥45 → amber (Needs work)
- <45 → red (Weak)

### DD-04: Question feedback card structure
Each question card follows this layout from top to bottom:
1. Question text (serif 17px)
2. Badge row: question type tag + score badge
3. "What was good:" block — green left-border
4. "What was missing:" block — red left-border
5. Signal bars (resume_signals + behavioural_signals as horizontal progress bars)
6. Rewrite suggestion — accent background blockquote

### DD-05: Report screen — two-pane layout with waveform timeline
**Decision:** Report screen has: (a) decorative waveform with question marker ticks at top, (b) left rail of question list, (c) main area toggling between Overview pane and per-question Question pane.
**Components:**
- `Waveform`: 120 deterministic bars (Math.sin/cos pattern), question marker ticks from transcript timestamps
- `AudioPlayer`: real `<audio>` element connected to `/api/audio/{sessionId}`, supports play/pause/seek/speed (1×/1.5×/2×)
- `OverviewPane`: ScoreDial + SignalBars (universal_scores) + type breakdown + strengths/gaps + improvement priorities
- `QuestionPane`: transcript on left (with timestamp seek buttons) + feedback cards on right

### DD-06: Home screen — editorial hero + company round stitching
**Decision:** Home screen leads with an editorial headline ("You interviewed at *Company*"), then shows company cards with round progress bars (R1/R2/R3 colored by score), then 4 stat cards, then recent interviews list.
**Key function:** `groupByCompany()` groups sessions by company name, shows companies with >1 session or ≥1 report, max 3 companies shown.

### DD-07: History screen — filterable table
**Decision:** History screen is a flat table with filter pills (All/Strong/Good/Needs work/Weak) and a search input. Rows show: company (serif), role, score badge, duration (mono), date.

---

## Part 4 — Agent Evaluation Rules (Enforced)

### ER-01: RCA evaluated on process only
Root Cause Analysis specialist never evaluates whether the candidate found the "right" root cause. Score is 100% on structured reasoning: clarification questions asked, instrumentation check first, hypothesis tree, prioritisation rationale, specific data sources named.

### ER-02: Jumping to solution = always flagged
If a candidate answers a product improvement or design question without first clarifying scope/user/constraints, this is flagged as a critical gap regardless of solution quality. Jumping to solutions is the #1 PM product case failure mode.

### ER-03: Classifier confidence < 0.6 → general type
Threads where classifier confidence is below 0.6 are classified as `general` and routed to a general PM agent. User can manually reclassify in the UI.

### ER-04: "No questions asked" = critical gap
If a candidate says "no I'm good" or declines to ask questions at the end, the Candidate Questions Specialist flags this as a critical gap regardless of how the rest of the interview went.

### ER-05: Aggregator synthesises from structured JSON only
The aggregator must never receive raw transcript text. It receives only structured JSON outputs from each specialist. Enforced at the pipeline orchestration layer.

---

## Part 5 — What Is Out of Scope for v1

| Feature | Status | Notes |
|---------|--------|-------|
| Google SSO / Supabase Auth | v2 | Removed from v1 — see PD-03 |
| File upload (mp3/mp4/wav/m4a) | v2 | Removed from v1 — see PD-04 |
| Cloud sync | v2 | Local SQLite only |
| Windows support | v2 | WASAPI loopback |
| macOS 12 full support | v2 | Mic-only fallback |
| Engineering / Design role analysis | v2 | Only specialist prompts change |
| Live coaching / real-time hints | Out of scope | Contradicts PD-01 |
| Sharing / exporting reports | v2 | |
| Team / recruiter accounts | v2 | |
| JD auto-fetch from LinkedIn/Greenhouse | v2 | Paste-only in v1 |
| Transcript corrections by user | v2 | |

---

## Part 6 — What Agents Must Preserve

- Do not delete or rewrite recorded session data in `sessions/` unless explicitly asked.
- Do not silently change the session folder contract used by the `app/` pipeline.
- Keep Python compatibility aligned with `>=3.11,<3.13` in `app/`.
- **Always update `change_log.md` whenever you make any code or documentation change.** Include timestamp (IST), files changed, and a short summary. No exceptions.
- The InterviewIQ frontend lives in `frontend/`. The backend pipeline lives in `app/`. Do not mix them.
- Do not modify files prefixed `old_` — they are archived legacy code.

---

## Part 7 — Legacy Python Files (old_ prefix)

Files prefixed `old_` in `app/` and `scripts/` and `tests/` are archived Whisper+pyannote code. They are kept for reference only and must not be modified or imported.

| Old file | Was |
|----------|-----|
| `app/old_transcription.py` | Local Whisper transcription |
| `app/old_ui.py` | Tkinter UI |
| `app/old_analysis_ui.py` | Analysis UI |
| `app/old_environment.py` | Env setup |
| `app/old_cli.py` | CLI entry |
| `app/old___main__.py` | Module entry |
| `scripts/old_analyze.py` | Analysis script |
| `scripts/old_test_transcribe_session.py` | Transcription test script |
| `scripts/old_test_diarize_session.py` | Diarization test script |
| `tests/old_test_transcription.py` | Transcription tests |
| `tests/old_test_ui.py` | UI tests |

The active backend is `app/server.py` (FastAPI) + `app/agents/` (Claude pipeline) + `app/assemblyai_v2.py` (transcription).
