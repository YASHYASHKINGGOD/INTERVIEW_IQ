# Change Log

This file is the manual running log for changes made in this workspace.

Logging rule:

- append a new entry for every meaningful code or documentation change
- use India time (`IST`) unless there is a reason not to
- include the timestamp, files changed, and a short summary

## Entries

### 2026-04-27 IST

Files changed:

- `app/server.py` — added GET/POST `/api/profile`, auto-include profile resume in pipeline
- `frontend/src/preload/index.ts` — added `window.api.profile.get/save`
- `frontend/src/renderer/src/env.d.ts` — added profile type declarations
- `frontend/src/renderer/src/screens/Profile.tsx` — new Profile screen
- `frontend/src/renderer/src/screens/NewInterview.tsx` — removed resume field, shows profile resume status
- `frontend/src/renderer/src/components/TopNav.tsx` — avatar navigates to /profile
- `frontend/src/renderer/src/App.tsx` — registered /profile route

Summary:

- Global profile stored in `profile.json` at project root (name + resume_text)
- Profile screen accessible by clicking YK avatar in TopNav; textarea for resume, word count shown, save button
- Pipeline auto-loads resume from profile.json if session has none (fallback in server.py)
- NewInterview: removed resume textarea; shows status pill (green if loaded, red if missing) with link to profile
- JD field stays but is clearly marked optional

### 2026-04-18 IST (session 9)

Files changed:

- `app/server.py` — added GET/POST/DELETE `/api/annotations/{session_id}` and `/api/annotations/{session_id}/{id}`
- `frontend/src/preload/index.ts` — added `window.api.annotations.get/save/delete`
- `frontend/src/renderer/src/env.d.ts` — added annotations type declarations
- `frontend/src/renderer/src/screens/Report.tsx` — added `SelectionComment` component, wrapped QuestionPane right column

Summary:

- Select any text in the feedback/what-landed/what-got-in-the-way panels → floating "✎ Comment" button appears at the selection
- Clicking opens a popover: selected text preview (truncated), 3 type pills (📝 Note / ❓ Question / 🚩 Flag), textarea, Save (⌘↵) / Cancel
- Saved to `sessions/{session_id}/annotations.json` as array of {id, thread_id, selected_text, comment, annotation_type, ts}
- Popover closes automatically after save with a "✓ Saved" flash

### 2026-04-18 IST (session 8)

Files changed:

- `frontend/src/renderer/src/screens/Report.tsx` — waveform moved to top-right column

Summary:

- Waveform timeline moved into the right column of the header, stacked above the audio player
- Right column is 420px wide: waveform card on top, audio player directly below
- Left column has title/role/badges; both columns align at the top
- Main grid (questions + transcript/feedback) now starts directly below the header row

### 2026-04-18 IST (session 7)

Files changed:

- `frontend/src/renderer/src/screens/Report.tsx` — header layout restructure

Summary:

- Audio player moved from inside the waveform card to the top-right of the header row (380px wide, aligned with title)
- Waveform timeline kept but slimmed: no `<AudioPlayer>` inside it, smaller padding, no separate card label row
- Questions/transcript/feedback grid now sits directly below the thinner waveform strip — less vertical distance from header to content

### 2026-04-18 IST (session 6)

Files changed:

- `frontend/src/renderer/src/screens/Home.tsx` — stripped to flat interview list
- `frontend/src/renderer/src/components/TopNav.tsx` — added "+ New interview" CTA

Summary:

- Removed hero section, companies section, stats cards, and latest session card from Home
- Home now shows a single flat table of all interviews (role, company, score, questions, duration, date) with inline delete
- "+ New interview" accent button added to TopNav top-right, before ⌘K and avatar

### 2026-04-18 IST (session 5)

Files changed:

- `app/server.py` — added `DELETE /api/sessions/{session_id}`
- `frontend/src/preload/index.ts` — added `window.api.sessions.delete`
- `frontend/src/renderer/src/env.d.ts` — fixed duplicate + added delete type
- `frontend/src/renderer/src/screens/History.tsx` — delete with confirm
- `frontend/src/renderer/src/screens/Home.tsx` — delete with confirm on recent list

Summary:

- Backend DELETE endpoint removes session directory via shutil.rmtree; requires session.json marker as safety guard
- History screen: each row has a trash (␡) icon that appears on hover; clicking shows inline "Delete? / Yes, delete / Cancel" confirm without a modal; row turns red-tinted during confirm
- Home recent interviews list: same inline confirm pattern
- Deletion optimistically removes the row from state on success

### 2026-04-18 IST (session 4)

Files changed:

- `frontend/src/renderer/src/screens/Progress.tsx` — full rewrite

Summary:

- Replaced static mock data with real data loaded from all sessions that have reports
- Loads all reports in parallel on mount, aggregates question-level data
- Two views: "By topic" and "By company"
- By topic: summary cards (avg score + count per type), then full question list per type with company/role/date + score badge; filterable by company
- By company: company cards with round progress bars, then per-round question lists; filterable by question type
- Stats row: total questions, distinct types, companies, overall avg score
- Every question row links to its report on click

### 2026-04-18 IST (session 3)

Files changed:

- `app/server.py` — added `GET/POST /api/feedback/{session_id}` endpoints
- `frontend/src/preload/index.ts` — added `window.api.feedback.get/save`
- `frontend/src/renderer/src/env.d.ts` — added `feedback` type declarations
- `frontend/src/renderer/src/screens/Report.tsx` — added `FeedbackWidget` component

Summary:

- Added per-question feedback system for rating AI prompt outputs
- Backend stores feedback in `sessions/{session_id}/prompt_feedback.json`; one entry per question (upsert by thread_id)
- FeedbackWidget: thumbs up 👍 / neutral 〜 / thumbs down 👎 rating, 6 tag chips (Wrong score, Missing context, Good structure, Too generic, Inaccurate, Very helpful), optional freetext comment
- Feedback is pre-loaded when report opens; widget shows "Saved" state if feedback already exists for that question
- Saved feedback persists across sessions and is readable for prompt improvement analysis

### 2026-04-18 IST (session 2)

Files changed:

- `frontend/src/renderer/src/screens/Report.tsx`

Summary:

- Bidirectional audio ↔ question wiring in Report screen
- Clicking a question in the left rail now seeks audio to that question's start time and plays it
- Clicking any bar in the waveform seeks audio to that time position and selects the corresponding question
- As audio plays, the left rail auto-selects whichever question is at the current playback time
- Extracted `getQuestionRange()` and `questionAtTime()` as top-level helpers shared by Waveform and the main component
- Added `onSeekTo` prop to Waveform; added `seekAndPlay()` helper and `timeupdate` effect in Report

### 2026-04-18 IST

Files changed:

- `frontend/src/renderer/src/styles/global.css` — complete rewrite
- `frontend/src/renderer/src/components/TopNav.tsx` — new design
- `frontend/src/renderer/src/screens/Home.tsx` — full rewrite
- `frontend/src/renderer/src/screens/Report.tsx` — full rewrite
- `frontend/src/renderer/src/screens/History.tsx` — rewrite
- `app/server.py` — audio streaming endpoint added
- `Agents.md` — updated with new architecture, design system, and change_log rule
- `README.md` — rewritten with correct run commands and repo layout
- 11 legacy files renamed with `old_` prefix (see Agents.md Part 7)

Summary:

- Implemented full design system from Claude Design handoff (InterviewIQ.html): Fraunces serif + JetBrains Mono + blue token palette, gradient background
- Home screen: editorial hero, company round-stitching (R1/R2/R3 progress bars), ScoreDial SVG, 4 stat cards, recent interviews list
- Report screen: decorative waveform with question marker ticks, AudioPlayer connected to FastAPI audio endpoint (range-request seekable), two-pane layout (question list left rail + Overview/Question panes), SignalBars for universal_scores (1–4 scale converted to 0–100)
- History screen: filterable table (All/Strong/Good/Needs work/Weak pills) + search input
- TopNav: ✳ logo, nav links, ⌘K kbd hint, avatar
- Added `/api/audio/{session_id}` FastAPI endpoint with HTTP range request support for audio seeking
- Archived old Whisper/pyannote files with `old_` prefix
- Agents.md rule added: always update change_log.md on every change

### 2026-04-10 20:30:00 IST

Files changed:

- `app/agents/__init__.py`, `base.py`, `models.py`, `segmentation.py`, `classifier.py`, `resume.py`, `behavioural.py`, `product_case.py`, `candidate_questions.py`, `aggregator.py`, `pipeline.py`
- `scripts/run_agents.py`
- `pyproject.toml`
- `.env.example`

Summary:

- built the full 7-agent InterviewIQ pipeline as `app/agents/`
- Segmentation → Classifier → parallel specialists (Resume, Behavioural, ProductCase, CandidateQuestions) → Aggregator
- LLM provider swappable via INTERVIEWER_LLM env var (claude default, openai supported)
- Aggregator never sees raw transcript — only structured specialist outputs
- CLI: `python scripts/run_agents.py --session <id>` writes report to `analysis/agent_report.json`
- Added `anthropic>=0.40.0` to pyproject.toml; added ANTHROPIC_API_KEY and INTERVIEWER_LLM to .env.example

Verification:

- `./.venv/bin/python -m compileall app/agents/ scripts/run_agents.py`
- result: all files compiled cleanly

### 2026-04-10 18:47:00 IST

Files changed:

- `app/assemblyai_v2.py`
- `scripts/test_assemblyai_v2.py`
- `tests/test_assemblyai_v2.py`
- `README.md`
- `CODEX.md`
- `change_log.md`

Summary:

- added an isolated AssemblyAI v2 workflow that keeps transcription plus diarization separate from translation
- added a new script with `transcribe`, `translate`, and `run-all` modes that writes into `sessions/<session_id>/assemblyai_v2/`
- preserved the existing local Whisper and pyannote flow and the older AssemblyAI test script unchanged
- documented the new v2 workflow in the README and technical notes
- patched the AssemblyAI v2 transcription request to use `speech_models` after the API rejected the deprecated `speech_model` field

Verification:

- `./.venv/bin/python -m unittest discover -s tests`
- `./.venv/bin/python -m compileall app scripts tests`

### 2026-04-09 20:45:02 IST

Files changed:

- `app/models.py`
- `app/transcription.py`
- `tests/test_session_store.py`
- `tests/test_transcription.py`
- `README.md`
- `CODEX.md`
- `change_log.md`

Summary:

- added per-channel normalized artifact tracking to chunk metadata
- changed multichannel transcription to split audible channels into separate mono files, transcribe each side independently, and merge the results chronologically
- labeled channel-separated transcripts as `MIC`, `SPEAKER`, and `CHANNEL_XX` instead of relying on mixed-audio diarization for those sessions
- kept `session_audio.wav` as the mixed playback artifact and retained the mono fallback path for single-channel sessions
- updated tests and documentation for the new channel-separated transcription flow

Verification:

- `./.venv/bin/python -m unittest discover -s tests`
- result: `Ran 22 tests ... OK`

### 2026-04-09 17:41:00 IST

Files changed:

- `Agents.md`
- `CODEX.md`
- `change_log.md`

Summary:

- added `Agents.md` with the project goal, current workspace state, workflow, constraints, and contributor guidance
- added `CODEX.md` with the technical architecture, runtime requirements, module map, processing pipeline, data artifacts, UI surface, and testing notes
- initialized `change_log.md` to track future changes with timestamps

Verification:

- `./.venv/bin/python -m unittest discover -s tests`
- result: `Ran 18 tests ... OK`
