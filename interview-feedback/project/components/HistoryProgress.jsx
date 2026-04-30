// History + Progress screens

function HistoryScreen({ setRoute }) {
  const [filter, setFilter] = useState("all");
  const filtered = DATA.interviews.filter(i => filter === "all" || i.label === filter);

  return (
    <div className="page-pad">
      <div className="eyebrow mb-8">History</div>
      <h1 className="display" style={{ fontSize: 40 }}>21 interviews, 14 hours of tape.</h1>
      <p className="lede mt-12" style={{ maxWidth: 560 }}>
        Your complete archive. Every report stays local, searchable forever.
      </p>

      <div className="row mt-32 mb-16" style={{ justifyContent: "space-between" }}>
        <div className="row gap-4">
          {[["all","All"],["strong","Strong"],["good","Good"],["needs","Needs work"],["weak","Weak"]].map(([k,l]) => (
            <button key={k}
              onClick={() => setFilter(k)}
              className="btn"
              style={{
                padding: "6px 12px", fontSize: 12.5,
                background: filter === k ? "var(--ink)" : "transparent",
                color: filter === k ? "var(--paper)" : "var(--muted)",
                border: filter === k ? "1px solid var(--ink)" : "1px solid var(--line)",
              }}>
              {l}
            </button>
          ))}
        </div>
        <div className="row gap-8">
          <input className="input" placeholder="Search by role, company, question..." style={{ width: 280, padding: "7px 12px", fontSize: 13 }} />
        </div>
      </div>

      <div className="card-flat">
        <div className="row" style={{
          padding: "10px 22px", borderBottom: "1px solid var(--line)",
          background: "var(--paper-2)",
        }}>
          {["","Company", "Role", "Score", "Type mix", "Duration", "Date"].map((h, i) => (
            <div key={i} className="eyebrow" style={{
              flex: i === 0 ? "0 0 50px" : i === 1 ? 1.6 : 1,
              fontSize: 10.5,
            }}>{h}</div>
          ))}
        </div>
        {filtered.map((iv, i) => (
          <button key={iv.id}
            onClick={() => setRoute({ name: "report", id: iv.id })}
            style={{
              width: "100%", display: "flex", alignItems: "center",
              padding: "16px 22px",
              borderBottom: i < filtered.length - 1 ? "1px solid var(--line)" : "none",
              textAlign: "left", transition: "background 0.1s", background: "transparent",
            }}
            onMouseEnter={e => e.currentTarget.style.background = "var(--card)"}
            onMouseLeave={e => e.currentTarget.style.background = "transparent"}
          >
            <div style={{ flex: "0 0 50px" }}>
              <ScoreDial score={iv.score} label={iv.label} size={38} strokeWidth={2} />
            </div>
            <div style={{ flex: 1.6 }}>
              <div className="serif" style={{ fontSize: 16 }}>{iv.company}</div>
            </div>
            <div style={{ flex: 1, fontSize: 13, color: "var(--ink-2)" }}>{iv.role}</div>
            <div style={{ flex: 1 }}>
              <Badge label={iv.label}>{labelText(iv.label)}</Badge>
            </div>
            <div style={{ flex: 1, fontSize: 12 }} className="text-muted">
              {iv.questions} Qs
            </div>
            <div style={{ flex: 1, fontSize: 12 }} className="text-muted mono">{fmtMin(iv.duration)}</div>
            <div style={{ flex: 1, fontSize: 12 }} className="text-muted">{iv.date}</div>
          </button>
        ))}
      </div>
    </div>
  );
}

function ProgressScreen({ setRoute }) {
  const trend = DATA.progressTrend;
  const maxScore = 100;
  const chartW = 820, chartH = 220, pad = 24;

  const points = trend.map((t, i) => ({
    x: pad + (i / (trend.length - 1)) * (chartW - pad * 2),
    y: chartH - pad - (t.score / maxScore) * (chartH - pad * 2),
    ...t,
  }));
  const path = points.map((p, i) => `${i === 0 ? "M" : "L"} ${p.x} ${p.y}`).join(" ");
  const area = path + ` L ${points[points.length-1].x} ${chartH - pad} L ${points[0].x} ${chartH - pad} Z`;

  return (
    <div className="page-pad">
      <div className="eyebrow mb-8">Progress</div>
      <h1 className="display" style={{ fontSize: 40 }}>You're getting sharper.</h1>
      <p className="lede mt-12" style={{ maxWidth: 560 }}>
        Trailing 30 days. One low day in mid-April pulled the line down — but behavioural and "your questions" are both trending up meaningfully.
      </p>

      {/* Big chart */}
      <div className="card mt-32" style={{ padding: "28px 32px" }}>
        <div className="row mb-16" style={{ justifyContent: "space-between" }}>
          <span className="eyebrow">Overall score · last 8 sessions</span>
          <div className="row gap-16 text-muted" style={{ fontSize: 12 }}>
            <span>Average <span style={{ color: "var(--ink)", fontWeight: 500 }}>52</span></span>
            <span>Best <span style={{ color: "var(--strong)", fontWeight: 500 }}>71</span></span>
            <span>Trend <span style={{ color: "var(--strong)", fontWeight: 500 }}>+8</span></span>
          </div>
        </div>
        <svg width="100%" height={chartH} viewBox={`0 0 ${chartW} ${chartH}`} style={{ display: "block" }}>
          {/* gridlines */}
          {[25, 50, 75].map(v => {
            const y = chartH - pad - (v / maxScore) * (chartH - pad * 2);
            return (
              <g key={v}>
                <line x1={pad} y1={y} x2={chartW - pad} y2={y} stroke="var(--line)" strokeWidth="1" strokeDasharray="2 4" />
                <text x={pad - 6} y={y + 3} fontSize="10" fill="var(--faint)" textAnchor="end" fontFamily="JetBrains Mono">{v}</text>
              </g>
            );
          })}
          <path d={area} fill="var(--accent-paper)" />
          <path d={path} fill="none" stroke="var(--accent)" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
          {points.map((p, i) => (
            <g key={i}>
              <circle cx={p.x} cy={p.y} r="4" fill="var(--card)" stroke="var(--accent)" strokeWidth="2" />
              <text x={p.x} y={chartH - 6} fontSize="10" fill="var(--muted)" textAnchor="middle" fontFamily="JetBrains Mono">{p.date}</text>
              <text x={p.x} y={p.y - 10} fontSize="11" fill="var(--ink)" textAnchor="middle" fontWeight="500" fontFamily="Fraunces">{p.score}</text>
            </g>
          ))}
        </svg>
      </div>

      {/* By type */}
      <div className="mt-32">
        <h2 className="section mb-16">By question type</h2>
        <div style={{ display: "grid", gridTemplateColumns: "repeat(4, 1fr)", gap: 12 }}>
          {DATA.typeBreakdown.map(t => {
            const color =
              t.score >= 70 ? "var(--strong)" :
              t.score >= 55 ? "var(--accent)" :
              t.score >= 40 ? "var(--needs)" : "var(--weak)";
            return (
              <div key={t.type} className="card" style={{ padding: 22 }}>
                <div className="eyebrow mb-8">{t.type}</div>
                <div className="row" style={{ alignItems: "baseline", gap: 8 }}>
                  <span className="serif" style={{ fontSize: 38, letterSpacing: "-0.02em", color }}>{t.score}</span>
                  <span className="mono" style={{ fontSize: 12, color: t.trend.startsWith("+") ? "var(--strong)" : "var(--weak)" }}>
                    {t.trend}
                  </span>
                </div>
                <div className="text-muted mt-4" style={{ fontSize: 12 }}>{t.count} questions this month</div>
                <div className="signal-track mt-12"><div className="signal-fill" style={{ width: t.score + "%", background: color }} /></div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Patterns */}
      <div className="mt-32">
        <h2 className="section mb-16">Patterns we're seeing</h2>
        <div className="card" style={{ padding: 28 }}>
          <div className="col gap-20">
            {[
              { tag: "repeat offender", title: "You jump to solutions on product cases.", detail: "On 7 of 12 product cases you named solutions in the first 30 seconds with zero clarifying questions. This is the single highest-leverage thing to fix." },
              { tag: "improving", title: "Quantified outcomes are up 3x.", detail: "March: 1 in 4 resume answers ended on a number. April: 3 in 4. Keep pushing." },
              { tag: "unused", title: "You've only been asked 1 estimation question.", detail: "If you're targeting Google, Meta, or Stripe — practice 3 estimations before the next round." },
            ].map((p, i) => (
              <div key={i} className="row gap-16" style={{ alignItems: "flex-start" }}>
                <div style={{
                  padding: "3px 10px", fontSize: 10.5,
                  background: "var(--paper-2)", borderRadius: 4,
                  color: "var(--muted)", fontFamily: "JetBrains Mono",
                  letterSpacing: "0.05em", textTransform: "uppercase",
                  flexShrink: 0, marginTop: 2,
                }}>{p.tag}</div>
                <div className="flex-1">
                  <div className="serif" style={{ fontSize: 18, letterSpacing: "-0.015em" }}>{p.title}</div>
                  <div className="text-muted mt-4" style={{ fontSize: 13.5, lineHeight: 1.6 }}>{p.detail}</div>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}

Object.assign(window, { HistoryScreen, ProgressScreen });
