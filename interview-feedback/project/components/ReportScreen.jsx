// Report screen — question-by-question deep dive
// Layout: left rail (question timeline) + right pane (deep dive OR summary)

function AudioPlayer({ startSec = 0, endSec = null, totalSec = 1800, label = null, compact = false }) {
  const [playing, setPlaying] = useState(false);
  const [pos, setPos] = useState(startSec);
  const [rate, setRate] = useState(1);
  const max = endSec || totalSec;

  useEffect(() => {
    if (!playing) return;
    const id = setInterval(() => {
      setPos(p => {
        const n = p + rate;
        if (n >= max) { setPlaying(false); return max; }
        return n;
      });
    }, 1000);
    return () => clearInterval(id);
  }, [playing, rate, max]);

  const pct = ((pos - startSec) / (max - startSec)) * 100;

  return (
    <div className="card" style={{
      padding: compact ? "10px 14px" : "14px 18px",
      display: "flex", alignItems: "center", gap: 14,
      background: "var(--paper-2)",
      border: "1px solid var(--line)",
    }}>
      <button
        onClick={() => setPlaying(p => !p)}
        style={{
          width: 36, height: 36, borderRadius: "50%",
          background: "var(--accent)", color: "#fff",
          display: "flex", alignItems: "center", justifyContent: "center",
          flexShrink: 0, fontSize: 13,
        }}
      >
        {playing ? "❚❚" : "▶"}
      </button>
      <div className="flex-1">
        {label && !compact && <div className="mono text-muted" style={{ fontSize: 10.5, letterSpacing: "0.08em", textTransform: "uppercase", marginBottom: 6 }}>{label}</div>}
        <div
          onClick={e => {
            const rect = e.currentTarget.getBoundingClientRect();
            const p = (e.clientX - rect.left) / rect.width;
            setPos(startSec + p * (max - startSec));
          }}
          style={{
            height: 6, background: "var(--line)", borderRadius: 3,
            position: "relative", cursor: "pointer",
          }}
        >
          <div style={{
            position: "absolute", left: 0, top: 0, bottom: 0,
            width: `${pct}%`, background: "var(--accent)", borderRadius: 3,
          }} />
          <div style={{
            position: "absolute", left: `${pct}%`, top: "50%",
            transform: "translate(-50%, -50%)",
            width: 12, height: 12, borderRadius: "50%",
            background: "#fff", border: "2px solid var(--accent)",
          }} />
        </div>
      </div>
      <span className="mono text-muted" style={{ fontSize: 11, minWidth: 78, textAlign: "right" }}>
        {fmtDuration(pos)} / {fmtDuration(max)}
      </span>
      <button
        onClick={() => setRate(r => r === 1 ? 1.5 : r === 1.5 ? 2 : 1)}
        style={{
          fontSize: 11, padding: "3px 8px", borderRadius: 4,
          background: "var(--card)", border: "1px solid var(--line)",
          color: "var(--muted)", fontFamily: "JetBrains Mono",
        }}
      >
        {rate}×
      </button>
    </div>
  );
}

Object.assign(window, { AudioPlayer });

function ReportScreen({ setRoute, interviewId, tweaks }) {
  const interview = DATA.interviews.find(i => i.id === interviewId) || DATA.interviews[0];
  const questions = DATA.questions;

  const [selectedId, setSelectedId] = useState(null); // null = summary view, "_transcript" = full transcript
  const [showTranscript, setShowTranscript] = useState({});
  const [rewriteMode, setRewriteMode] = useState(false);

  const selected = selectedId && selectedId !== "_transcript" ? questions.find(q => q.id === selectedId) : null;
  const isTranscriptView = selectedId === "_transcript";

  // Build waveform (deterministic)
  const totalSec = 1800;
  const waveBars = useMemo(() => {
    const arr = [];
    for (let i = 0; i < 140; i++) {
      arr.push(0.15 + 0.85 * Math.abs(Math.sin(i * 0.3) + 0.6 * Math.cos(i * 0.7)) / 1.6);
    }
    return arr;
  }, []);

  return (
    <div className="page-pad-wide">
      {/* Report header */}
      <button className="btn btn-plain mb-16" onClick={() => setRoute({ name: "home" })} style={{ marginLeft: -10 }}>
        ← Back to home
      </button>

      <div className="row" style={{ alignItems: "flex-start", gap: 24, justifyContent: "space-between", flexWrap: "wrap" }}>
        <div style={{ minWidth: 0, flex: "1 1 auto" }}>
          <div className="eyebrow mb-8">Report · Apr 18, 2026 · {fmtMin(interview.duration)}</div>
          <h1 className="display" style={{ fontSize: 36, lineHeight: 1.1 }}>
            <span style={{ fontStyle: "italic" }}>{interview.role}</span> at {interview.company}
          </h1>
          <div className="row gap-12 mt-16 text-muted" style={{ fontSize: 13, flexWrap: "wrap" }}>
            <Badge label={interview.label}>{labelText(interview.label)} · {interview.score}</Badge>
            <span>{questions.length} questions detected</span>
            <span>·</span>
            <span>You spoke {Math.round(interview.talkRatio * 100)}% of the time</span>
          </div>
        </div>
        <div className="row gap-8">
          <button className="btn btn-ghost">Export as PDF</button>
          <button className="btn btn-ghost">Add notes</button>
        </div>
      </div>

      {/* Waveform timeline — the navigational spine */}
      <div className="card mt-24" style={{ padding: "20px 24px" }}>
        <div className="row mb-8" style={{ justifyContent: "space-between", fontSize: 12 }}>
          <span className="eyebrow">Interview timeline</span>
          <div className="row gap-16 text-muted mono" style={{ fontSize: 11 }}>
            <span className="row gap-6">
              <span style={{ width: 8, height: 8, background: "var(--ink-2)", borderRadius: 1 }} />
              small talk
            </span>
            <span className="row gap-6">
              <span style={{ width: 8, height: 8, background: "var(--accent)", borderRadius: 1 }} />
              question
            </span>
            <span>{fmtMin(interview.duration)}</span>
          </div>
        </div>
        <div className="waveform-container">
          <div className="waveform">
            {waveBars.map((h, i) => {
              const t = (i / waveBars.length) * totalSec;
              const inQ = questions.find(q => t >= q.start && t <= q.end);
              const isSelectedQ = selected && inQ && inQ.id === selected.id;
              return (
                <div key={i}
                  className={`wave-bar ${inQ ? "in-question" : ""}`}
                  style={{
                    height: `${h * 100}%`,
                    background: isSelectedQ ? "var(--accent-ink)" :
                                inQ ? "var(--accent)" : "var(--line-2)",
                    cursor: inQ ? "pointer" : "default",
                  }}
                  onClick={() => inQ && setSelectedId(inQ.id)}
                />
              );
            })}
          </div>
          <div className="wave-markers">
            {questions.map(q => {
              const pct = (q.start + (q.end - q.start) / 2) / totalSec * 100;
              return (
                <div key={q.id} className="wave-marker" style={{ left: `${pct}%` }}>
                  <div className="wave-q-tick" style={{ left: "50%" }} />
                  <span style={{ fontSize: 10 }}>Q{q.index}</span>
                </div>
              );
            })}
          </div>
        </div>
        <div style={{ marginTop: 12 }}>
          <AudioPlayer
            key={selected ? selected.id : "full"}
            startSec={selected ? selected.start : 0}
            endSec={selected ? selected.end : interview.duration}
            totalSec={interview.duration}
            label={selected ? `Playing Q${selected.index} — question & answer` : "Full interview audio"}
          />
        </div>
      </div>

      {/* Main grid */}
      <div style={{ display: "grid", gridTemplateColumns: "320px 1fr", gap: 24, marginTop: 20 }}>
        {/* LEFT RAIL — question list */}
        <div>
          <div className="row mb-12" style={{ alignItems: "baseline", justifyContent: "space-between", paddingLeft: 4 }}>
            <div className="eyebrow">8 questions</div>
            <button
              onClick={() => setSelectedId(null)}
              className="btn btn-plain"
              style={{
                fontSize: 11.5, padding: "3px 8px",
                color: !selected && !isTranscriptView ? "var(--ink)" : "var(--faint)",
                textDecoration: !selected && !isTranscriptView ? "underline" : "none",
                textUnderlineOffset: 3,
              }}
            >
              Summary
            </button>
          </div>

          <div className="col gap-4">
            {questions.map(q => {
              const active = selected?.id === q.id;
              return (
                <button key={q.id}
                  onClick={() => setSelectedId(q.id)}
                  style={{
                    width: "100%", padding: "12px 14px", textAlign: "left",
                    borderRadius: 10,
                    background: active ? "var(--card)" : "transparent",
                    border: active ? "1px solid var(--line-2)" : "1px solid transparent",
                    display: "flex", gap: 12, alignItems: "flex-start",
                    cursor: "pointer", transition: "background 0.1s",
                  }}
                  onMouseEnter={e => { if (!active) e.currentTarget.style.background = "var(--paper-2)"; }}
                  onMouseLeave={e => { if (!active) e.currentTarget.style.background = "transparent"; }}
                >
                  <span className="mono" style={{
                    fontSize: 10.5, color: "var(--faint)",
                    minWidth: 20, paddingTop: 2,
                  }}>
                    Q{q.index}
                  </span>
                  <div className="flex-1" style={{ minWidth: 0 }}>
                    <div style={{ fontSize: 13.5, lineHeight: 1.35, color: "var(--ink)" }}>
                      {q.text}
                    </div>
                    <div className="row gap-6 mt-8">
                      <Badge variant="neutral">{q.typeLabel}</Badge>
                      <Badge label={q.label}>{labelText(q.label)}</Badge>
                    </div>
                  </div>
                </button>
              );
            })}
          </div>
        </div>

        {/* RIGHT PANE */}
        <div>
          {!selected && !isTranscriptView ? (
            <OverviewPane interview={interview} setSelectedId={setSelectedId} questions={questions} />
          ) : isTranscriptView ? (
            <FullTranscriptPane interview={interview} questions={questions} setSelectedId={setSelectedId} />
          ) : (
            <QuestionPane
              key={selected.id}
              question={selected}
              showTranscript={showTranscript[selected.id]}
              toggleTranscript={() => setShowTranscript(s => ({ ...s, [selected.id]: !s[selected.id] }))}
              rewriteMode={rewriteMode}
              setRewriteMode={setRewriteMode}
              tweaks={tweaks}
            />
          )}
        </div>
      </div>
    </div>
  );
}

// ---------- OVERVIEW PANE ----------
function OverviewPane({ interview, setSelectedId, questions }) {
  return (
    <div className="col gap-16">
      {/* Score hero */}
      <div className="card" style={{ padding: 32 }}>
        <div className="row gap-24" style={{ alignItems: "center" }}>
          <ScoreDial score={interview.score} label={interview.label} size={112} strokeWidth={5} />
          <div className="flex-1">
            <div className="eyebrow mb-4">Overall score</div>
            <div className="serif" style={{ fontSize: 36, lineHeight: 1.1 }}>
              {labelText(interview.label)}. Room to grow.
            </div>
            <p className="text-muted mt-8" style={{ fontSize: 14, maxWidth: 580 }}>
              You showed real mission fit and a genuine story. Your weakest thread was structure — particularly on product cases, where you jumped to solutions without clarifying.
            </p>
          </div>
        </div>

        <div className="hr mt-24 mb-24" />

        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 32 }}>
          <div>
            <div className="eyebrow mb-12">Universal signals</div>
            <SignalBars signals={interview.signals} />
          </div>
          <div>
            <div className="eyebrow mb-12">Question type breakdown</div>
            {DATA.typeBreakdown.map(t => (
              <div key={t.type} className="row gap-12" style={{ padding: "8px 0", borderBottom: "1px solid var(--line)" }}>
                <span style={{ fontSize: 13, flex: 1 }}>{t.type}</span>
                <span className="mono text-muted" style={{ fontSize: 11 }}>{t.count}</span>
                <span className="mono" style={{ fontSize: 12, color: t.score >= 60 ? "var(--strong)" : "var(--needs)", width: 28, textAlign: "right" }}>{t.score}</span>
                <span className="mono" style={{ fontSize: 11, color: t.trend.startsWith("+") ? "var(--strong)" : "var(--weak)", width: 34, textAlign: "right" }}>{t.trend}</span>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Strengths + Gaps */}
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12 }}>
        <div className="card" style={{ padding: 24 }}>
          <div className="row gap-8 mb-16">
            <span style={{ color: "var(--strong)", fontSize: 16 }}>✓</span>
            <span className="eyebrow">What went well</span>
          </div>
          <ul className="col gap-12" style={{ listStyle: "none" }}>
            {interview.strengths.map((s, i) => (
              <li key={i} style={{ fontSize: 13.5, lineHeight: 1.6, color: "var(--ink-2)" }}>{s}</li>
            ))}
          </ul>
        </div>
        <div className="card" style={{ padding: 24 }}>
          <div className="row gap-8 mb-16">
            <span style={{ color: "var(--weak)", fontSize: 16 }}>✕</span>
            <span className="eyebrow">What got in the way</span>
          </div>
          <ul className="col gap-12" style={{ listStyle: "none" }}>
            {interview.gaps.map((g, i) => (
              <li key={i} style={{ fontSize: 13.5, lineHeight: 1.6, color: "var(--ink-2)" }}>{g}</li>
            ))}
          </ul>
        </div>
      </div>

      {/* Priorities */}
      <div className="card" style={{ padding: 28 }}>
        <div className="eyebrow mb-16">Before your next round</div>
        <div className="col gap-16">
          {interview.improvementPlan.map((p, i) => (
            <div key={i} className="row gap-16" style={{ alignItems: "flex-start" }}>
              <span className="serif" style={{
                fontSize: 32, lineHeight: 0.9, color: "var(--accent)",
                minWidth: 28, textAlign: "right",
              }}>{String(i+1).padStart(2,"0")}</span>
              <div className="flex-1">
                <div className="serif" style={{ fontSize: 18, letterSpacing: "-0.01em" }}>{p.title}</div>
                <div className="text-muted mt-4" style={{ fontSize: 13.5, lineHeight: 1.6 }}>{p.detail}</div>
              </div>
            </div>
          ))}
        </div>
        <div className="mt-20" style={{ padding: "14px 16px", background: "var(--paper-2)", borderRadius: 10 }}>
          <div className="row" style={{ justifyContent: "space-between", alignItems: "center" }}>
            <span style={{ fontSize: 13 }}>Start with the highest-impact question from this round:</span>
            <button className="btn btn-accent" onClick={() => setSelectedId("q7")}>Open Q7: Tilda product case →</button>
          </div>
        </div>
      </div>
    </div>
  );
}

// ---------- QUESTION PANE ----------
function QuestionPane({ question, showTranscript, toggleTranscript, rewriteMode, setRewriteMode, tweaks }) {
  const q = question;

  return (
    <div className="col gap-16">
      {/* MAIN: transcript ↔ feedback side-by-side */}
      <div style={{ display: "grid", gridTemplateColumns: "minmax(320px, 0.85fr) 1fr", gap: 16, alignItems: "start" }}>

        {/* LEFT — verbatim transcript, sticky */}
        <div className="card" style={{ padding: 0, overflow: "hidden", position: "sticky", top: 16, alignSelf: "start" }}>
          <div className="row" style={{
            padding: "12px 18px", borderBottom: "1px solid var(--line)",
            justifyContent: "space-between", alignItems: "center",
            background: "var(--paper-2)",
          }}>
            <div className="col gap-2">
              <span className="eyebrow">Q{q.index} · Transcript</span>
              <span className="text-faint mono" style={{ fontSize: 10.5 }}>
                {fmtDuration(q.start)}–{fmtDuration(q.end)} · {labelText(q.label)} {q.score}
              </span>
            </div>
            <Badge label={q.label}>{q.score}</Badge>
          </div>
          <div style={{ padding: "18px 22px 22px", maxHeight: "70vh", overflowY: "auto" }}>
            <div className="col gap-14">
              {q.transcript.map((t, i) => (
                <div key={i} className="col gap-4">
                  <div className="mono" style={{
                    fontSize: 10, letterSpacing: "0.1em",
                    textTransform: "uppercase",
                    color: t.speaker === "candidate" ? "var(--accent)" : "var(--faint)",
                    fontWeight: 500,
                  }}>
                    {t.speaker === "candidate" ? "You" : "Interviewer"}
                  </div>
                  <p style={{
                    fontSize: 14, lineHeight: 1.65,
                    color: t.speaker === "candidate" ? "var(--ink)" : "var(--muted)",
                    fontStyle: t.speaker === "candidate" ? "normal" : "italic",
                  }}>
                    {t.text}
                  </p>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* RIGHT — feedback column */}
        <div className="col gap-16">
          {/* Feedback */}
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12 }}>
            <FeedbackCard title="What landed" items={q.good} tone="good" />
            <FeedbackCard title="What got in the way" items={q.bad} tone="bad" />
          </div>
        </div>
      </div>
    </div>
  );
}

function FeedbackCard({ title, items, tone }) {
  const color = tone === "good" ? "var(--strong)" : "var(--weak)";
  const bg = tone === "good" ? "var(--strong-soft)" : "var(--weak-soft)";
  const icon = tone === "good" ? "✓" : "✕";
  return (
    <div className="card" style={{ padding: 24 }}>
      <div className="row gap-8 mb-16">
        <span style={{
          width: 20, height: 20, borderRadius: 4,
          background: bg, color: color,
          display: "flex", alignItems: "center", justifyContent: "center",
          fontSize: 12, fontWeight: 600,
        }}>{icon}</span>
        <span className="eyebrow" style={{ color }}>{title}</span>
      </div>
      <ul className="col gap-10" style={{ listStyle: "none" }}>
        {items.map((t, i) => (
          <li key={i} style={{ fontSize: 13.5, lineHeight: 1.6, color: "var(--ink-2)" }}>
            {t}
          </li>
        ))}
      </ul>
    </div>
  );
}

// ---------- FULL TRANSCRIPT PANE ----------
function FullTranscriptPane({ interview, questions, setSelectedId }) {
  // Build a merged transcript stream with question markers and small-talk gaps
  const [search, setSearch] = useState("");
  const stream = [];
  questions.forEach((q, idx) => {
    stream.push({ kind: "question", q });
    q.transcript.forEach((t, i) => {
      stream.push({ kind: "turn", turn: t, qIndex: q.index, start: q.start, qId: q.id });
    });
  });

  const s = search.toLowerCase();

  return (
    <div className="col gap-16">
      <div className="card" style={{ padding: 24 }}>
        <div className="row" style={{ justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 12 }}>
          <div>
            <div className="eyebrow mb-4">Full transcript</div>
            <div className="serif" style={{ fontSize: 22, letterSpacing: "-0.015em" }}>
              {fmtMin(interview.duration)} · {questions.length} threads · 2 speakers
            </div>
          </div>
          <div className="row gap-8">
            <input className="input" placeholder="Search transcript…" value={search}
              onChange={e => setSearch(e.target.value)}
              style={{ width: 220, padding: "7px 12px", fontSize: 13 }} />
            <button className="btn btn-ghost" style={{ fontSize: 12 }}>Download .txt</button>
            <button className="btn btn-ghost" style={{ fontSize: 12 }}>Copy all</button>
          </div>
        </div>
      </div>

      <div className="card" style={{ padding: 24 }}>
        <div className="eyebrow mb-12">Full interview audio</div>
        <AudioPlayer startSec={0} endSec={interview.duration} totalSec={interview.duration} />
      </div>

      <div className="card" style={{ padding: "28px 32px" }}>
        <div className="col gap-20">
          {stream.map((item, i) => {
            if (item.kind === "question") {
              return (
                <div key={i} className="row gap-12" style={{
                  alignItems: "center",
                  padding: "10px 0",
                  borderTop: i === 0 ? "none" : "1px dashed var(--line)",
                  marginTop: i === 0 ? 0 : 8,
                }}>
                  <span className="mono" style={{
                    fontSize: 10.5, color: "var(--accent)",
                    padding: "2px 8px", background: "var(--accent-soft)",
                    borderRadius: 4, letterSpacing: "0.06em",
                  }}>
                    Q{item.q.index} · {fmtDuration(item.q.start)}
                  </span>
                  <button
                    onClick={() => setSelectedId(item.q.id)}
                    className="serif"
                    style={{
                      fontSize: 16, lineHeight: 1.35,
                      color: "var(--ink)", textAlign: "left", flex: 1,
                      letterSpacing: "-0.01em", cursor: "pointer",
                    }}
                  >
                    {item.q.text}
                  </button>
                  <Badge label={item.q.label}>{labelText(item.q.label)} · {item.q.score}</Badge>
                </div>
              );
            }
            const t = item.turn;
            const match = !s || t.text.toLowerCase().includes(s);
            if (!match) return null;
            return (
              <div key={i} className="row" style={{ alignItems: "flex-start", gap: 20 }}>
                <div style={{ width: 96, flexShrink: 0 }}>
                  <div className="mono" style={{
                    fontSize: 10, letterSpacing: "0.1em",
                    textTransform: "uppercase",
                    color: t.speaker === "candidate" ? "var(--accent)" : "var(--faint)",
                    fontWeight: 500,
                  }}>
                    {t.speaker === "candidate" ? "You" : "Interviewer"}
                  </div>
                </div>
                <p style={{
                  fontSize: 14.5, lineHeight: 1.7,
                  color: t.speaker === "candidate" ? "var(--ink)" : "var(--muted)",
                  fontStyle: t.speaker === "candidate" ? "normal" : "italic",
                  flex: 1,
                }}>
                  {s && match ? highlightMatch(t.text, s) : t.text}
                </p>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}

function highlightMatch(text, q) {
  if (!q) return text;
  const parts = text.split(new RegExp(`(${q.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")})`, "gi"));
  return parts.map((p, i) =>
    p.toLowerCase() === q.toLowerCase()
      ? <mark key={i} style={{ background: "var(--accent-soft)", color: "var(--accent-ink)", padding: "0 2px", borderRadius: 2 }}>{p}</mark>
      : p
  );
}

Object.assign(window, { ReportScreen, FullTranscriptPane });