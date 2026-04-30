// New Interview + Recording flow

function NewInterviewScreen({ setRoute, startRecording }) {
  const [form, setForm] = useState({ role: "", company: "", seniority: "", jd: "", resume: "" });
  const set = (k, v) => setForm(f => ({ ...f, [k]: v }));

  return (
    <div className="page-pad" style={{ maxWidth: 780 }}>
      <button className="btn btn-plain mb-16" onClick={() => setRoute({ name: "home" })} style={{ marginLeft: -10 }}>
        ← Back
      </button>
      <div className="eyebrow mb-8">New session</div>
      <h1 className="display" style={{ fontSize: 38 }}>Set the stage.</h1>
      <p className="lede mt-12" style={{ maxWidth: 560 }}>
        Context sharpens the feedback. Skip any field — everything below is optional and editable after the fact.
      </p>

      <div className="card mt-32" style={{ padding: 32 }}>
        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 18 }}>
          <div className="field">
            <label>Role</label>
            <input className="input" placeholder="e.g. Senior Product Manager"
              value={form.role} onChange={e => set("role", e.target.value)} />
          </div>
          <div className="field">
            <label>Company</label>
            <input className="input" placeholder="e.g. Tilda Research"
              value={form.company} onChange={e => set("company", e.target.value)} />
          </div>
          <div className="field" style={{ gridColumn: "1 / -1" }}>
            <label>Seniority</label>
            <select className="select" value={form.seniority} onChange={e => set("seniority", e.target.value)}>
              <option value="">Select level</option>
              <option>Associate PM</option>
              <option>Product Manager</option>
              <option>Senior PM</option>
              <option>Staff PM</option>
              <option>Director</option>
            </select>
          </div>
          <div className="field" style={{ gridColumn: "1 / -1" }}>
            <label>Job description</label>
            <textarea className="textarea" placeholder="Paste the JD — used to tailor feedback to the role's domain"
              value={form.jd} onChange={e => set("jd", e.target.value)} />
          </div>
          <div className="field" style={{ gridColumn: "1 / -1" }}>
            <label>Resume</label>
            <textarea className="textarea" placeholder="Paste your resume — used to cross-reference your answers against your CV"
              value={form.resume} onChange={e => set("resume", e.target.value)} />
          </div>
        </div>

        <div className="mt-24" style={{
          padding: "16px 18px", borderRadius: 10,
          background: "var(--accent-paper)", border: "1px solid var(--accent-soft)",
          display: "flex", alignItems: "flex-start", gap: 14
        }}>
          <div style={{
            width: 10, height: 10, marginTop: 6, borderRadius: 50,
            background: "var(--accent)", flexShrink: 0,
            boxShadow: "0 0 0 3px rgba(217,119,87,0.18)"
          }} />
          <div>
            <div style={{ fontSize: 14, fontWeight: 500, color: "var(--accent-ink)" }}>Ready to capture</div>
            <div className="text-muted mt-4" style={{ fontSize: 13, lineHeight: 1.55 }}>
              We'll record both sides — your mic and the interviewer via ScreenCaptureKit. Click Start, then join your Meet or Zoom call. The app runs silently in your menu bar.
            </div>
          </div>
        </div>

        <div className="row mt-24 gap-12" style={{ justifyContent: "flex-end" }}>
          <button className="btn btn-ghost" onClick={() => setRoute({ name: "home" })}>Cancel</button>
          <button className="btn btn-plain" onClick={() => alert("Upload an .mp3 / .mp4 / .wav / .m4a recording")}>
            Upload file instead
          </button>
          <button className="btn btn-accent btn-lg" onClick={() => { startRecording(form); setRoute({ name: "recording" }); }}>
            Start recording  →
          </button>
        </div>
      </div>
    </div>
  );
}

function RecordingScreen({ setRoute, recSeconds, stopRecording, pauseRecording, paused, bookmarks, addBookmark }) {
  // Faux live waveform
  const bars = useMemo(() => {
    return Array.from({ length: 60 }, () => 0.15 + Math.random() * 0.85);
  }, []);

  const [tick, setTick] = useState(0);
  useEffect(() => {
    const id = setInterval(() => setTick(t => t + 1), 140);
    return () => clearInterval(id);
  }, []);

  const liveBars = bars.map((b, i) =>
    paused ? 0.3 : Math.min(1, b * (0.6 + 0.6 * Math.abs(Math.sin((tick + i * 3) / 6))))
  );

  return (
    <div className="page-pad" style={{ maxWidth: 780 }}>
      <div className="eyebrow mb-8">Live</div>
      <h1 className="display" style={{ fontSize: 36 }}>
        {paused ? "Paused." : "Recording your interview."}
      </h1>
      <p className="lede mt-12" style={{ maxWidth: 520 }}>
        Stay on your call. This window can go in the background — just keep the dock open. Your audio is buffered locally in 30-second chunks.
      </p>

      <div className="card mt-32" style={{ padding: 28 }}>
        <div className="row" style={{ justifyContent: "space-between", alignItems: "center" }}>
          <div className="row gap-12">
            <div style={{
              width: 12, height: 12, borderRadius: "50%",
              background: paused ? "var(--faint)" : "var(--accent)",
              animation: paused ? "none" : "pulse 1.8s infinite ease-in-out"
            }} />
            <span className="mono" style={{ fontSize: 24, letterSpacing: "0.02em" }}>
              {String(Math.floor(recSeconds/60)).padStart(2,"0")}:{String(recSeconds%60).padStart(2,"0")}
            </span>
          </div>
          <div className="text-muted mono" style={{ fontSize: 12 }}>
            MIC · INTERVIEWER  ·  Tilda Research · Senior PM
          </div>
        </div>

        <div style={{
          height: 110, marginTop: 24, marginBottom: 24,
          display: "flex", alignItems: "center", gap: 3,
        }}>
          {liveBars.map((h, i) => (
            <div key={i} style={{
              flex: 1,
              height: `${h * 100}%`,
              background: i < liveBars.length - 6 ? "var(--ink-2)" : "var(--accent)",
              borderRadius: 1,
              opacity: paused ? 0.4 : 1,
              transition: "height 0.12s ease-out",
            }} />
          ))}
        </div>

        <div className="row gap-8" style={{ justifyContent: "center" }}>
          <button className="btn btn-ghost" onClick={pauseRecording}>
            {paused ? "Resume" : "Pause"}
          </button>
          <button className="btn btn-ghost" onClick={addBookmark}>
            ⚑ Bookmark this moment
          </button>
          <button className="btn btn-primary" style={{ background: "var(--weak)", color: "#fff" }}
            onClick={() => { stopRecording(); setRoute({ name: "processing" }); }}>
            Stop & analyse
          </button>
        </div>
      </div>

      {bookmarks.length > 0 && (
        <div className="mt-24">
          <div className="eyebrow mb-8">Bookmarks this session</div>
          <div className="card-flat">
            {bookmarks.map((b, i) => (
              <div key={i} className="row" style={{
                padding: "10px 16px",
                borderBottom: i < bookmarks.length - 1 ? "1px solid var(--line)" : "none",
                fontSize: 13
              }}>
                <span className="mono text-muted" style={{ width: 60 }}>
                  {String(Math.floor(b/60)).padStart(2,"0")}:{String(b%60).padStart(2,"0")}
                </span>
                <span className="text-muted">Marked for review</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

function ProcessingScreen({ setRoute, interviewId }) {
  const steps = [
    { key: "upload", label: "Uploading audio", detail: "48.2 MB · AssemblyAI" },
    { key: "transcribe", label: "Transcribing + diarizing", detail: "Identifying speakers" },
    { key: "segment", label: "Segmenting questions", detail: "Detected 8 threads" },
    { key: "classify", label: "Classifying question types", detail: "Resume · Behavioural · Product case" },
    { key: "analyse", label: "Running specialist agents", detail: "8 in parallel" },
    { key: "aggregate", label: "Synthesising report", detail: "Overall score + priorities" },
  ];
  const [activeIdx, setActiveIdx] = useState(0);
  useEffect(() => {
    if (activeIdx >= steps.length) {
      const t = setTimeout(() => setRoute({ name: "report", id: interviewId || "int_9f2" }), 600);
      return () => clearTimeout(t);
    }
    const t = setTimeout(() => setActiveIdx(i => i + 1), 1100);
    return () => clearTimeout(t);
  }, [activeIdx]);

  return (
    <div className="page-pad" style={{ maxWidth: 620 }}>
      <div className="eyebrow mb-8">Processing · about 4 minutes</div>
      <h1 className="display" style={{ fontSize: 36 }}>Let's see how that went.</h1>
      <p className="lede mt-12">
        Seven specialist agents are reading your transcript. You don't need to stay here — we'll notify you when the report is ready.
      </p>

      <div className="card mt-32" style={{ padding: 24 }}>
        {steps.map((s, i) => {
          const done = i < activeIdx;
          const active = i === activeIdx;
          return (
            <div key={s.key} className="row gap-16" style={{
              padding: "14px 4px",
              borderBottom: i < steps.length - 1 ? "1px solid var(--line)" : "none",
              opacity: done || active ? 1 : 0.4,
              transition: "opacity 0.3s",
            }}>
              <div style={{
                width: 22, height: 22, borderRadius: 50,
                display: "flex", alignItems: "center", justifyContent: "center",
                background: done ? "var(--strong)" : active ? "var(--accent)" : "transparent",
                border: done || active ? "none" : "1px solid var(--line-2)",
                color: "#fff", fontSize: 12, fontWeight: 600,
              }}>
                {done ? "✓" : active ? <span style={{
                  width: 8, height: 8, borderRadius: 50, background: "#fff",
                  animation: "pulse 1.2s infinite"
                }} /> : ""}
              </div>
              <div className="flex-1">
                <div style={{ fontSize: 14, fontWeight: 500 }}>{s.label}</div>
                <div className="text-muted" style={{ fontSize: 12.5 }}>{s.detail}</div>
              </div>
              {active && <span className="mono text-faint" style={{ fontSize: 11 }}>running…</span>}
              {done && <span className="mono text-muted" style={{ fontSize: 11 }}>done</span>}
            </div>
          );
        })}
      </div>

      <div className="row gap-8 mt-16" style={{ justifyContent: "flex-end" }}>
        <button className="btn btn-plain" onClick={() => setRoute({ name: "home" })}>
          Notify me when ready
        </button>
      </div>
    </div>
  );
}

Object.assign(window, { NewInterviewScreen, RecordingScreen, ProcessingScreen });
