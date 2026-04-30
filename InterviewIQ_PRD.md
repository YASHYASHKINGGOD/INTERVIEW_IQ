# InterviewIQ — Product Requirements Document

**PM Interview Feedback Desktop Application**
Version 1.1 | MVP | Mac Desktop | PM Role Focus | ScreenCaptureKit audio

---

| Field | Value |
|-------|-------|
| Status | Draft — ready for engineering review |
| Version | 1.1 — updated audio capture to ScreenCaptureKit (no BlackHole) |
| Target platform | macOS 13 Ventura+ (Electron + React + Python + Swift helper) |
| Primary persona | Product Manager candidates |
| Transcription | AssemblyAI (free tier — 100 hrs/month) |
| LLM | Swappable — Claude API or GPT-4o |
| Storage | Local SQLite + optional cloud sync (v2) |
| Audio capture | ScreenCaptureKit — zero install, one permission prompt, no restart |

---

## 1. Problem Statement

PM interviews are high-stakes, highly structured, and extremely hard to self-evaluate. Candidates finish an interview with no useful signal — they don't know if they rambled, missed the Result in their STAR answers, failed to clarify before solving, or used too many filler words. Generic feedback from interviewers rarely arrives, and when it does, it is vague.

Existing tools either record calls without analysis (Otter.ai, Fireflies) or provide generic interview practice without evaluating a real interview (Pramp, Interviewing.io). No product analyses an actual PM interview recording and returns structured, question-level feedback mapped to PM-specific evaluation frameworks.

> **The core insight:** The most valuable feedback loop is not practice — it is post-game analysis of a real interview. Athletes watch game tape. PM candidates have never had that.

---

## 2. User Persona

### Primary — The active PM candidate

| Field | Detail |
|-------|--------|
| Who | Product Manager, 2–8 years experience, actively interviewing |
| Goal | Get a PM role at a target company. Improve with every interview. |
| Pain | No structured feedback. Cannot self-identify patterns across interviews. |
| Context | Has 3–6 interviews lined up. Interviews on Google Meet or Zoom on Mac. |
| Tech comfort | Moderate. Will install a Mac app if the value is clear. |
| Willingness to pay | Yes — if feedback is specific and actionable. |

### Jobs to be done

- Know exactly what I did wrong in today's interview, question by question
- Understand which question type is my weakest (resume, behavioural, product case)
- Track whether I am improving across interviews over time
- Get concrete rewrite suggestions — not just "be more specific"

---

## 3. User Journey — End to End

### 3.1 Setup (one time)

1. User downloads and installs InterviewIQ.app on their Mac (macOS 13 Ventura or later)
2. On first launch, app requests Screen Recording permission — standard macOS permission prompt, same as Loom or Zoom. User clicks Allow.
3. That is it. No audio driver install. No system restart. No audio routing changes.
4. Creates account via Google SSO. Free tier active immediately.
5. App confirms audio capture is working with a 5-second test that shows both mic and app audio are being detected.

### 3.2 Before an interview (optional but recommended)

1. User taps **New Interview**
2. Optionally fills in: Role, Company, Seniority level, Job description (paste or skip)
3. Optionally uploads their resume — used by the Resume agent for CV cross-referencing
4. This context is saved and passed to all AI agents for more targeted feedback
5. User taps **Start Recording** before joining the call. App begins capturing system audio silently.

### 3.3 During the interview

1. App runs silently in the menu bar. A small red dot indicates recording is active.
2. No UI, no distraction. User focuses entirely on their interview.
3. Audio is buffered locally in 30-second chunks in case of crash.

### 3.4 After the interview

1. User taps **Stop Recording** in the menu bar
2. App shows processing screen: Uploading → Transcribing → Analysing → Done
3. If role/company was not entered before, user is prompted to add it now (optional)
4. Processing completes in 3–6 minutes for a 45-minute interview
5. Feedback report opens automatically inside the app

### 3.5 Reviewing feedback

1. User sees overall score, top 3 strengths, top 3 gaps on the summary screen
2. User scrolls through each detected question with its score and specific feedback
3. Each question shows: type detected, sub-type, score, what was missing, and a concrete suggestion
4. User can edit the question type if the classifier got it wrong
5. User can add personal notes to any question
6. Report is saved to interview history automatically

### 3.6 Tracking progress

1. Dashboard shows all past interviews in a timeline
2. Charts show score trend over time, per question type
3. Weakest question type surfaced prominently — "Your behavioural answers have improved but product case is your gap"

> **Edge case — user forgot to start recording:** App shows a prominent Upload Recording button on the New Interview screen. User can upload any .mp3, .mp4, .wav, or .m4a file and get the same feedback. This also covers users on macOS 12 or below who cannot use ScreenCaptureKit.

---

## 4. Feature Scope — MVP

### In scope

- System audio capture via ScreenCaptureKit (macOS 13+) — no driver install, one permission prompt
- Mic-only fallback for macOS 12 and below — with clear warning that interviewer audio will be missing
- File upload fallback (.mp3, .mp4, .wav, .m4a)
- AssemblyAI transcription + speaker diarization
- Speaker labelling — user confirms "I am Speaker A"
- Multi-agent analysis pipeline (segmentation → classifier → specialists → aggregator)
- PM question types: Resume, Behavioural/HR, Product Case Study (8 sub-types), Candidate Questions
- Per-question feedback: type, sub-type, score, gap, concrete improvement suggestion
- Overall scorecard with universal signals: Clarity, Structure, Specificity, Confidence, Conciseness
- Optional pre-interview context: role, company, JD, resume
- Interview history with progress tracking
- Google SSO authentication

### Out of scope for MVP

- Real-time coaching or live hints during the interview
- Engineering or Design role analysis (v2)
- Windows support (v2) — ScreenCaptureKit is Mac-only
- macOS 12 and below full support — mic-only fallback provided
- Sharing or exporting reports externally
- Team/recruiter accounts
- Interview scheduling or calendar integration

---

## 5. Technical Architecture

### 5.1 Stack overview

| Component | Detail |
|-----------|--------|
| Desktop shell | Electron 28 — wraps React UI and spawns Python subprocess |
| Frontend | React 18 + TypeScript — all UI screens rendered in Electron |
| Backend / pipeline | Python 3.11 — AssemblyAI integration, agent orchestration |
| Audio capture | ScreenCaptureKit (macOS 13+) via bundled Swift helper |
| Swift helper | Small native Swift binary bundled in app — calls ScreenCaptureKit API, streams PCM audio to Python via named pipe or temp file |
| Transcription + diarization | AssemblyAI API — single call returns transcript + speaker labels |
| Agent orchestration | Plain Python asyncio — no frameworks, full control |
| LLM calls | Swappable — Claude API (default) or OpenAI GPT-4o via env var |
| Local storage | SQLite via SQLAlchemy |
| Auth | Supabase Auth — Google SSO, JWT stored locally |
| IPC | Electron IPC bridge — React calls Python via Electron main process |

### 5.2 Audio capture — ScreenCaptureKit

> **Why ScreenCaptureKit replaces BlackHole:** BlackHole requires installing a kernel audio driver, changing system audio output routing, and restarting the Mac — 4–6 steps of high-friction onboarding. ScreenCaptureKit is Apple's own framework for app-level audio capture. It requires one permission prompt, identical to how Loom or Zoom request screen recording. Zero install, zero restart, zero audio routing changes.

**How it works**
- ScreenCaptureKit (macOS 13+) captures audio output from a specific app — e.g. Chrome running Meet, or the Zoom app — without touching system audio routing
- InterviewIQ bundles a small Swift binary (`capturer.swift`, ~150 lines) that calls the ScreenCaptureKit API, targets the user's meeting app, and writes a .wav file to /tmp/
- Electron spawns the Swift binary as a child process when the user taps Start Recording
- The Swift helper runs entirely on-device. No audio data leaves the Mac until the user initiates processing.

**Permission flow**
- First launch: macOS shows standard system prompt — "InterviewIQ would like to record your screen." User clicks Allow.
- Permission is remembered permanently — never asked again unless user revokes it
- If denied: app detects this, shows explanation screen with deep link to System Settings > Privacy & Security > Screen Recording

**What gets captured**
- System audio from the target app (interviewer's voice)
- Microphone audio (candidate's voice)
- Both channels mixed into a single stereo .wav, or kept as separate tracks for better diarization (configurable)

**OS version handling**

| macOS version | Support |
|---------------|---------|
| macOS 15 Sequoia | Full support |
| macOS 14 Sonoma | Full support |
| macOS 13 Ventura | Full support |
| macOS 12 Monterey | Mic-only fallback with warning |
| macOS 11 and below | Not supported — file upload always available |

### 5.3 Data flow

| Step | What happens | Output |
|------|-------------|--------|
| 1 | Swift helper calls ScreenCaptureKit API | Captures system audio from Meet/Zoom + mic |
| 2 | PCM audio written to temp file | interview_{id}.wav saved to /tmp/ |
| 3 | Python uploads to AssemblyAI | Multipart upload, returns transcript_id |
| 4 | AssemblyAI processes async | JSON with words[], utterances[], speakers[] |
| 5 | Speaker labelling | UI shows 5s clip — user confirms candidate vs interviewer |
| 6 | Segmentation agent | Returns threads[] JSON array |
| 7 | Classifier agent | Returns type label + confidence per thread |
| 8 | Specialist agents (parallel) | asyncio.gather() fires all specialists simultaneously |
| 9 | Aggregator agent | Synthesizes all specialist outputs into final report JSON |
| 10 | Report saved to SQLite | Full report persisted — available offline forever |
| 11 | React renders report | Feedback UI opens automatically in app |

---

## 6. Agent Design

Each agent is a Python async function with a structured prompt template. No orchestration framework — just `asyncio.gather()` for parallel execution. LLM provider is swappable via environment variable (`INTERVIEWER_LLM=claude` or `openai`).

---

### Agent 1 — Segmentation

| Field | Detail |
|-------|--------|
| Runs | Once per interview |
| Input | Full labelled transcript from AssemblyAI (utterances + speaker tags + timestamps) |
| Output | threads[] — array of conversation threads, each containing opening question, all follow-up turns, and speaker labels |
| Model | claude-3-5-haiku or gpt-4o-mini — structural extraction, not reasoning |
| Timeout | 30 seconds. Retry once. If fails, surface error to user. |

**Output structure per thread:**
```json
{
  "thread_id": 1,
  "opening_question": "Tell me about a time you disagreed with an engineer",
  "question_start_timestamp": "4:12",
  "has_followups": true,
  "talk_time_warning": false,
  "turns": [
    { "speaker": "interviewer", "text": "...", "timestamp": "4:12" },
    { "speaker": "candidate", "text": "...", "timestamp": "4:18" },
    { "speaker": "interviewer", "text": "What would you do differently?", "timestamp": "7:22" },
    { "speaker": "candidate", "text": "...", "timestamp": "7:30" }
  ]
}
```

**Edge cases**
- Small talk at start/end — ignored (greetings, thank-yous, scheduling logistics). "Do you have any questions for us" is NOT ignored — treated as a distinct evaluable thread
- Candidate asks clarifying question back — kept inside the thread as a turn, not a new thread
- Interviewer interrupts mid-answer — kept as part of the same thread
- Very long monologue (>5 minutes) — flagged as `talk_time_warning: true`
- Only one speaker detected — app surfaces warning. Processing continues but diarization feedback is skipped.

---

### Agent 2 — Classifier

| Field | Detail |
|-------|--------|
| Runs | Once per thread (lightweight, fast) |
| Input | opening_question text + first candidate answer turn only |
| Output | { type, confidence: 0.0–1.0, reasoning } |
| Model | claude-3-5-haiku or gpt-4o-mini — classification only |
| Timeout | 15 seconds per call. Runs sequentially before specialists fire. |

**Classification rules**

| Type | Signals |
|------|---------|
| `resume` | Questions anchored to specific CV work. "Tell me about a project you worked on", "what metrics did you move at X", "walk me through your time at Y company" |
| `behavioural` | Questions about the person's identity and motivations. "Tell me about yourself", "why do you want to leave", "why PM", "biggest weakness" |
| `product_case` | All product thinking. Improvement, design, prioritisation, metrics, estimation, strategy, RCA, favourite product |
| `candidate_questions` | "Do you have any questions for us". Always routed to Candidate Questions Specialist regardless of confidence score |
| `general` | Culture fit, hypothetical opinion questions, or anything not fitting above |

**Edge cases**
- Confidence < 0.6 — classified as `general`, sent to general PM agent rather than forcing a wrong specialist
- User can correct classification in UI — correction saved for future improvement
- Multi-part questions — classified by dominant type

---

### Agent 3 — Resume Specialist

| Field | Detail |
|-------|--------|
| Runs | Once per resume-classified thread, in parallel |
| Input | Full thread + role + company + JD (if provided) + candidate resume (if provided) |
| Output | Structured feedback JSON |
| Model | claude-sonnet or gpt-4o |
| Key context | If resume uploaded, agent cross-references answer against CV — checking for accuracy, depth, and whether they are telling the full story of their impact |

**Evaluation criteria**
- **Quantification** — did they use specific numbers, percentages, and scale? ("grew DAU by 40% from 200K to 280K" vs "grew DAU significantly")
- **Ownership language** — "I decided / I led / I owned" vs "we did / the team built"
- **Depth over breadth** — deep on one example rather than listing multiple surface-level projects
- **Resume accuracy** — if resume provided, did answer match or expand on what is written? Discrepancies flagged.
- **Role relevance** — does the example connect to the target role and company?
- **Narrative coherence** — clear problem → action → outcome structure

**Edge cases**
- No resume provided — general feedback without CV cross-referencing. UI nudges user to upload resume.
- Answer references project not on resume — flagged as potential inconsistency
- Very short answer (<30 seconds) — flagged as underdeveloped
- Candidate deflects to team credit throughout — flagged specifically, rewrite examples provided

---

### Agent 4 — Behavioural / HR Specialist

| Field | Detail |
|-------|--------|
| Runs | Once per behavioural-classified thread, in parallel |
| Input | Full thread + role + company + JD (if provided) |
| Output | Structured feedback JSON |
| Model | claude-sonnet or gpt-4o |
| Scope | Questions about who the candidate is, their motivations, self-awareness, and fit — not specific work output |

**What counts as behavioural / HR**

"Tell me about yourself", "why do you want to leave", "why this company", "why PM", "where do you see yourself in 5 years", "biggest weakness", "how would colleagues describe you", "what motivates you"

**Evaluation criteria**
- **Authenticity** — genuine vs rehearsed and generic
- **Company research signal** — for "why this company", did they cite specific products, strategy, or mission details?
- **Self-awareness** — for weakness questions, genuine reflection + real mitigation? Or a non-weakness weakness ("I work too hard")?
- **Career narrative** — coherent story connecting background to the role
- **Conciseness** — behavioural answers should be 60–90 seconds
- **Energy and conviction** — genuine enthusiasm for this specific role

**Edge cases**
- Career switcher — "why PM" narrative evaluated specifically for credibility
- Negative framing for "why leaving" — badmouthing current employer is flagged explicitly
- "Tell me about yourself" that becomes a CV recitation — flagged, expects a narrative
- Very long answer (>3 minutes) — flagged as conciseness issue

---

### Agent 5 — Product Case Study Specialist

| Field | Detail |
|-------|--------|
| Runs | Once per product-case-classified thread, in parallel |
| Input | Full thread + role + company + JD (if provided) |
| Output | Structured feedback JSON with sub-type detection and framework scores |
| Model | claude-sonnet or gpt-4o |
| Scope | All product thinking — improvement, design, prioritisation, favourite product, metrics, estimation, product strategy, root cause analysis |

**Product case sub-types**

| Sub-type | Example questions |
|----------|------------------|
| Product improvement | "How would you improve X", "what would you change about Y" |
| Product design | "Design a product for X", "build something for Y user" |
| Prioritisation | "How would you prioritise these features", "limited eng bandwidth, what do you build first" |
| Favourite product | "What is your favourite product and why", "what product is well-designed" |
| Metrics | "How would you measure success for X", "what is the north star metric for Y" |
| Estimation | "Estimate the number of X", "how many Y are there in Z", "size the market for W" |
| Product strategy | "Flipkart wants to launch car tires — should they?", "should Zomato enter grocery", "new competitor entered your market, what do you do" |
| Root cause analysis | "DAU dropped 20% at Zomato — find out why", "conversions fell this week, investigate" |

**Framework: CUSCM (improvement and design sub-types)**
- **Clarify** — did they ask clarifying questions before jumping to solutions? Evaluated in first 60 seconds. #1 failure mode is jumping to solutions immediately.
- **User** — specific user segment defined? Pain points shown? Avoided generic "all users"?
- **Solutions** — multiple options generated before picking one? Tradeoffs explained?
- **Criteria + Prioritise** — clear reasoning to narrow down? Impact vs effort, company strategy alignment?
- **Metrics** — how success would be measured? North star + guardrail metrics?

**Product strategy sub-type evaluation**
- Did they structure the problem before answering — define what "should" means (revenue, strategic fit, user trust)?
- Market analysis — market size, competition, dynamics, growing vs declining category?
- Strategic fit — does it fit the company's core strengths, brand, and existing user behaviour?
- Risks and second-order effects — operational complexity, brand dilution, regulatory issues, cannibalisation?
- **Clear recommendation** — definitive call with reasoning. Weak candidates hedge endlessly. Strong candidates make a call and defend it.
- Alternatives — build vs partner vs acquire considered?

**Root cause analysis sub-type evaluation**
- Did they ask clarifying questions before hypothesising? ("When did the drop start?", "Is it all users or a segment?", "Did anything ship recently?")
- Did they rule out data/instrumentation issues first? — always check "is this a real drop or a tracking bug" before assuming a product problem
- Structured hypothesis tree — supply side, demand side, technical, external dimensions
- Prioritisation of hypotheses — which to investigate first and why?
- Specific data they would look at — vague answers ("I'd look at the data") score low
- Multiple independent causes considered?
- **Note: RCA is evaluated 100% on process. There is no correct answer. The agent never evaluates whether the candidate found the "right" root cause.**

**Metrics sub-type evaluation**
- Goal first — defined what they are trying to achieve before picking metrics?
- North star — single primary metric that captures core value?
- Counter-metrics / guardrails — metrics to prevent gaming the north star?
- Listing 10+ metrics — flagged as lack of prioritisation

**Estimation sub-type evaluation**
- Breakdown structure — decomposed logically before calculating?
- Assumptions stated explicitly?
- Reasonableness check on final estimate?
- Process over answer — a well-structured estimate with a wrong number scores higher than a correct guess with no reasoning

**Edge cases**
- Candidate jumps to solution without clarifying — critical gap regardless of solution quality. Always flagged.
- Favourite product question — evaluated on specificity, depth of "why", whether real user problems identified, product taste vs generic praise. No CUSCM framework.
- Estimation wildly off — agent evaluates process not the number

---

### Agent 6 — Candidate Questions Specialist

> **Why this matters:** "Do you have any questions for us?" is not small talk. The questions a PM candidate asks reveal their strategic thinking, depth of company research, curiosity about the role, and whether they are evaluating the company as much as the company is evaluating them. Weak questions — or no questions — are a significant negative signal.

| Field | Detail |
|-------|--------|
| Runs | Once — triggered when segmentation detects the "do you have any questions" exchange |
| Input | Full candidate questions turn(s) + role + company + JD (if provided) |
| Output | Structured feedback JSON on question quality |
| Model | claude-sonnet or gpt-4o |
| Critical edge case | If candidate says "no, I think we covered everything" — flagged as a critical gap regardless of how the rest of the interview went |

**Evaluation criteria**
- **Did they ask any questions at all?** — "no I'm good" is a red flag. Flagged explicitly.
- **Research signal** — do questions show specific knowledge of the company, product, team, or role?
- **Strategic depth** — "How does the team decide what to build next quarter?" vs "What tools do you use?"
- **Role clarity** — smart questions about success metrics, team structure, what good looks like in 90 days?
- **Curiosity about challenges** — asking about real problems the team faces signals maturity
- **Two-way evaluation signal** — are they evaluating the company, not just trying to impress?
- **Quantity** — 1 generic question is nearly as weak as none. Strong candidates ask 2–4 substantive questions.

**Scoring tiers**

| Tier | Description |
|------|-------------|
| Strong | 2–4 specific, researched questions showing strategic thinking. At least one references company context. |
| Good | 1–2 decent questions, somewhat specific, but could be asked of any company |
| Needs work | Generic questions only — no research signal |
| Critical gap | No questions asked, or candidate explicitly declined |

Agent provides 2 example strong questions the candidate could have asked, tailored to role and company if context was provided.

---

### Agent 7 — Aggregator

| Field | Detail |
|-------|--------|
| Runs | Once — after ALL specialists and candidate questions agent complete |
| Input | All specialist feedback JSONs + candidate questions feedback + universal signal scores + interview metadata |
| Output | Final report JSON |
| Model | claude-sonnet or gpt-4o |
| Critical rule | Aggregator never sees the raw transcript. Only structured specialist outputs. Prevents re-hallucination from long context. |

**Output structure**
- `overall_score` — 0–100, weighted average across all questions
- `universal_scores` — { clarity, structure, specificity, confidence, conciseness } each 1–5
- `top_strengths` — string[3], specific, referenced to actual answers
- `top_gaps` — string[3], specific, prioritised by impact
- `improvement_priorities` — ranked list of 3 things to work on before next interview
- `question_type_breakdown` — score per type, shows weakest area
- `talk_time_ratio` — candidate vs interviewer speaking time percentage

**Edge cases**
- Only 1 question detected — report notes limited data, scores marked low confidence
- All questions same type — aggregator notes this, suggests preparing for other types
- Very high overall score (>90) — agent prompted to still find genuine improvement areas

---

## 7. Feedback Output Schema

Each question-level feedback object:

```json
{
  "thread_id": "string",
  "question_text": "string",
  "question_type": "resume | behavioural | product_case | candidate_questions | general",
  "product_case_subtype": "improvement | design | prioritisation | favourite_product | metrics | estimation | product_strategy | root_cause_analysis | null",
  "has_followups": "boolean",
  "score": "number 0-100",
  "score_label": "Strong | Good | Needs work | Weak",
  "what_was_good": "string[]",
  "what_was_missing": "string[]",
  "rewrite_suggestion": "string",
  "framework_scores": "object | null — CUSCM scores for product case improvement/design",
  "resume_signals": "object | null — { quantification, ownership_language, depth, relevance }",
  "behavioural_signals": "object | null — { authenticity, company_research, self_awareness, narrative, conciseness }",
  "talk_time_seconds": "number",
  "follow_up_gap": "boolean",
  "user_notes": "string | null",
  "type_corrected_by_user": "boolean"
}
```

---

## 8. Data Schema (SQLite)

**interviews**
`id, user_id, created_at, role, company, seniority, jd_text, resume_text, audio_file_path, duration_seconds, status`

status values: `recording | processing | complete | error`

**transcripts**
`id, interview_id, assemblyai_transcript_id, raw_json, speaker_map, created_at`

speaker_map example: `{ "SPEAKER_A": "candidate", "SPEAKER_B": "interviewer" }`

**threads**
`id, interview_id, thread_index, opening_question, question_type, product_case_subtype, confidence, type_corrected_by_user, turns_json, has_followups, talk_time_seconds`

**feedback**
`id, interview_id, thread_id, score, score_label, what_was_good, what_was_missing, rewrite_suggestion, framework_scores, resume_signals, behavioural_signals, follow_up_gap, user_notes, created_at`

**overall_reports**
`id, interview_id, overall_score, universal_scores, top_strengths, top_gaps, improvement_priorities, question_type_breakdown, talk_time_ratio, created_at`

---

## 9. Error Handling + Edge Cases

| Scenario | Handling |
|----------|---------|
| Screen Recording permission denied | App detects on launch. Shows explanation screen with deep link to System Settings > Privacy & Security > Screen Recording |
| macOS 12 or below | Warning on first launch. File upload surfaced prominently. Mic-only capture offered. |
| ScreenCaptureKit captures silence | Audio level monitor detects flat signal every 30 seconds. Warning shown. |
| Audio capture fails mid-interview | 30-second rolling buffer saved to disk. On crash recovery, app offers to process what was captured. |
| AssemblyAI upload fails | Retry 3 times with exponential backoff. If all fail, surface error with retry option. |
| Only 1 speaker detected | Warning shown. Processing continues. Diarization-dependent feedback skipped. |
| Segmentation finds 0 threads | Error: "No interview questions were detected. Check that both speakers were captured." |
| Classifier confidence < 0.6 | Thread sent to general PM agent. User can manually reclassify in UI. |
| Specialist agent timeout (>60s) | Timeout error per thread. Other threads continue. Failed thread shows "Analysis unavailable — tap to retry." |
| LLM returns malformed JSON | Retry once with explicit JSON formatting instruction. If still malformed, return raw text. |
| All agents fail | Full error state shown. Raw transcript still displayed so interview is not lost. |
| Very short interview (<5 min) | Warning: "This recording is shorter than a typical interview. Feedback may be limited." |
| Very long interview (>90 min) | Transcript split into two halves, processed separately, merged by aggregator. |
| No internet connection | Audio capture and local storage work offline. Analysis queued and auto-processed when connection restored. |
| AssemblyAI free tier exhausted | Clear error with link to upgrade. File upload still works. |

---

## 10. Success Metrics

### MVP launch targets (first 60 days)
- 50 interviews processed without critical errors
- Average processing time under 6 minutes for a 45-minute interview
- Classification accuracy > 85% (measured by user correction rate)
- User completes onboarding > 70% of attempts
- User returns for a second interview within 14 days > 40%

### Product health metrics (ongoing)
- Interviews per user per month — target 2+
- Feedback report open rate — target 80%
- Score correction rate — proxy for classification quality. Target <15%
- "Useful feedback" rating — optional 1-tap thumbs up/down per question. Target 70% positive
- Retention at 30 days — target 35%

---

## 11. Build Phases + Sequencing

### Phase 1 — Python pipeline (Week 1)
- Python script: takes a .wav file, sends to AssemblyAI, returns labelled transcript JSON
- Segmentation agent working end to end on real interview audio
- Classifier agent correctly labelling all question types and sub-types
- All specialist agents returning structured feedback JSON
- Aggregator producing final report JSON
- Full pipeline tested on 3 real interview recordings

### Phase 2 — Audio capture (Week 1–2)
- Swift helper binary: calls ScreenCaptureKit, captures system audio from target app + mic, outputs .wav
- Swift helper bundled inside Electron app — called as subprocess from Python
- macOS Screen Recording permission request flow — first launch prompt, settings deep link fallback
- Audio level monitor — detects silence and warns user during recording
- 30-second buffer / crash recovery
- macOS version check on launch — graceful fallback for macOS 12 and below

### Phase 3 — Electron shell (Week 2)
- Electron app bootstrapped with React
- IPC bridge: React calls Python subprocess
- Basic screens: Home, Recording, Processing, Report (unstyled)
- SQLite integration — interviews and reports persisted locally

### Phase 4 — UI + Auth (Week 3)
- All screens styled and functional
- Speaker labelling UI (play clip, confirm who is who)
- Full feedback report UI — per-question cards, scores, suggestions
- Interview history dashboard
- Progress tracking charts
- Supabase Google SSO auth

### Phase 5 — Polish + Beta (Week 4)
- Onboarding flow — Screen Recording permission prompt with clear explanation
- Error states and recovery flows
- File upload fallback
- Performance optimisation — target <6min processing
- Beta with 10 real PM candidates
- Fix top 5 issues from beta feedback

---

## 12. Open Questions

| Question | Status |
|----------|--------|
| LLM choice | Claude API vs GPT-4o. Both supported via env var. Recommendation: Claude for reasoning quality. |
| Pricing model | Free tier (N interviews/month) + paid subscription? Or pay-per-interview? Decide before public launch. |
| Cloud sync | Local SQLite for MVP. Supabase cloud sync planned for v2. |
| Windows support | V2. WASAPI loopback capture on Windows — no driver install needed, different implementation. |
| macOS 12 support | Currently mic-only fallback. Could add BlackHole as optional power-user path for macOS 12. |
| JD parsing | Currently paste raw text. Auto-fetch from LinkedIn/Greenhouse URL is strong v2 feature. |
| Transcript corrections | Should users edit transcript before analysis? Adds complexity, improves accuracy for unusual names. |
| Engineering role | Same agent architecture — only specialist prompts change. Settings toggle in v2. |

---

*InterviewIQ PRD v1.1 — Confidential*
