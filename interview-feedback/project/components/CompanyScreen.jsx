// Company prep view — stitches together all rounds for a single company,
// surfaces cross-round consistency feedback, and previews expected R3 questions.

function CompanyScreen({ setRoute, companyId }) {
  const company = DATA.companies.find(c => c.id === companyId) || DATA.companies[0];
  const rounds = company.rounds;
  const done = rounds.filter(r => r.id);
  const upcoming = rounds.find(r => !r.id);

  return (
    <div className="page-pad">
      {/* Back */}
      <button className="btn btn-plain" onClick={() => setRoute({ name: "home" })}
        style={{ fontSize: 13, marginBottom: 20 }}>
        ← Back to home
      </button>

      {/* Hero */}
      <div className="row" style={{ alignItems: "flex-start", gap: 40, flexWrap: "wrap" }}>
        <div className="flex-1" style={{ minWidth: 320 }}>
          <div className="eyebrow mb-12">Company prep · {done.length} rounds completed</div>
          <h1 className="display" style={{ maxWidth: 680 }}>
            <span style={{ fontStyle: "italic" }}>{company.name}</span>
          </h1>
          <p className="lede mt-8" style={{ maxWidth: 560 }}>
            {company.role}{company.stage ? ` · ${company.stage}` : ""}
          </p>
        </div>

        {company.nextRound && (
          <div className="card" style={{ padding: 22, width: 340 }}>
            <div className="eyebrow mb-10">Next up</div>
            <div className="serif" style={{ fontSize: 19, lineHeight: 1.3, letterSpacing: "-0.01em" }}>
              {company.nextRound.label}
            </div>
            <div className="text-muted mt-8" style={{ fontSize: 13 }}>
              {company.nextRound.when}
            </div>
            {company.nextRound.with !== "—" && (
              <div className="text-faint mt-4" style={{ fontSize: 12.5 }}>
                with {company.nextRound.with}
              </div>
            )}
            {upcoming && (
              <button className="btn btn-accent mt-16" style={{ width: "100%", justifyContent: "center" }}>
                Open prep brief →
              </button>
            )}
          </div>
        )}
      </div>

      {/* Rounds timeline */}
      <div className="mt-32">
        <h2 className="section mb-16">Rounds</h2>
        <div className="row" style={{ gap: 0, alignItems: "stretch", position: "relative" }}>
          {rounds.map((r, i) => (
            <div key={i} style={{ flex: 1, position: "relative" }}>
              {/* Connector line */}
              {i > 0 && (
                <div style={{
                  position: "absolute", left: "-50%", right: "50%", top: 28,
                  height: 1, background: "var(--line)", zIndex: 0,
                }} />
              )}
              <RoundCard r={r} onClick={() => r.id && setRoute({ name: "report", id: r.id })} />
            </div>
          ))}
        </div>
      </div>

      {/* Consistency — cross-round themes */}
      {company.consistency && (
        <div className="mt-40">
          <div className="row mb-16" style={{ alignItems: "baseline", justifyContent: "space-between" }}>
            <h2 className="section">What's consistent across your rounds</h2>
            <span className="text-faint mono" style={{ fontSize: 11 }}>
              synthesized from {done.length} rounds
            </span>
          </div>
          <p className="text-muted mb-20" style={{ fontSize: 14, maxWidth: 720, lineHeight: 1.6 }}>
            Patterns the interviewers have noticed — or are likely to compare notes on —
            stitched together from every conversation you've had with {company.name}.
          </p>

          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12 }}>
            {company.consistency.themes.map((t, i) => (
              <ConsistencyCard key={i} theme={t} />
            ))}
          </div>
        </div>
      )}

      {/* Expected questions for next round */}
      {company.consistency && company.consistency.expectedQuestions && upcoming && (
        <div className="mt-40">
          <div className="row mb-16" style={{ alignItems: "baseline", justifyContent: "space-between" }}>
            <h2 className="section">Likely questions for {upcoming.title}</h2>
            <button className="btn btn-ghost" style={{ fontSize: 12 }}>Regenerate with Claude</button>
          </div>
          <p className="text-muted mb-20" style={{ fontSize: 14, maxWidth: 720, lineHeight: 1.6 }}>
            Drawn from gaps the earlier panels flagged, and the shape of a typical {company.name} final round.
          </p>
          <div className="col gap-8">
            {company.consistency.expectedQuestions.map((eq, i) => (
              <div key={i} className="card" style={{ padding: "18px 22px" }}>
                <div className="row" style={{ alignItems: "flex-start", gap: 16 }}>
                  <span className="mono text-faint" style={{
                    fontSize: 11, paddingTop: 4, minWidth: 24,
                  }}>
                    Q{i + 1}
                  </span>
                  <div className="flex-1">
                    <p className="serif" style={{ fontSize: 16.5, lineHeight: 1.4, letterSpacing: "-0.01em" }}>
                      "{eq.q}"
                    </p>
                    <p className="text-muted mt-8" style={{ fontSize: 13, lineHeight: 1.55 }}>
                      <span className="mono" style={{ fontSize: 10, color: "var(--accent)", letterSpacing: "0.08em", textTransform: "uppercase" }}>Why →</span>{" "}
                      {eq.why}
                    </p>
                  </div>
                  <button className="btn btn-plain" style={{ fontSize: 12, padding: "4px 10px" }}>
                    Draft answer
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Add another company CTA */}
      <div className="mt-40 mb-40" />
    </div>
  );
}

function RoundCard({ r, onClick }) {
  const isDone = !!r.id;
  const isUpcoming = r.label === "upcoming";

  return (
    <div
      onClick={onClick}
      className="card"
      style={{
        padding: 20,
        cursor: isDone ? "pointer" : "default",
        margin: "0 6px",
        opacity: isUpcoming ? 1 : 1,
        border: isUpcoming ? "1px dashed var(--line-2)" : "1px solid var(--line)",
        background: isUpcoming ? "transparent" : "var(--card)",
        position: "relative",
      }}
    >
      {/* Round number dot */}
      <div style={{
        width: 36, height: 36, borderRadius: "50%",
        background: isDone ? "var(--accent-paper)" : "var(--paper-2)",
        border: isDone ? "1px solid var(--accent-soft)" : "1px dashed var(--line-2)",
        display: "flex", alignItems: "center", justifyContent: "center",
        marginBottom: 12,
      }}>
        <span className="serif" style={{
          fontSize: 16, color: isDone ? "var(--accent-ink)" : "var(--faint)",
        }}>
          {r.n}
        </span>
      </div>

      <div className="serif" style={{ fontSize: 16, lineHeight: 1.3, letterSpacing: "-0.01em" }}>
        {r.title}
      </div>
      <div className="text-muted mt-6" style={{ fontSize: 12.5 }}>
        {r.date} {r.duration ? `· ${fmtMin(r.duration)}` : ""}
      </div>
      <div className="text-faint mt-2" style={{ fontSize: 12 }}>
        {r.interviewer}
      </div>

      <div className="row mt-14" style={{ justifyContent: "space-between", alignItems: "center" }}>
        {isUpcoming ? (
          <span className="mono" style={{
            fontSize: 10.5, color: "var(--accent)",
            background: "var(--accent-soft)", padding: "3px 8px", borderRadius: 4,
            letterSpacing: "0.06em", textTransform: "uppercase",
          }}>Upcoming</span>
        ) : (
          <Badge label={r.label}>{labelText(r.label)}</Badge>
        )}
        {isDone && <span className="text-faint mono" style={{ fontSize: 11 }}>Open →</span>}
      </div>
    </div>
  );
}

function ConsistencyCard({ theme }) {
  const kindMeta = {
    gap: { icon: "↘", label: "Recurring gap", color: "var(--weak)", bg: "var(--weak-soft)" },
    strength: { icon: "↗", label: "Consistent strength", color: "var(--strong)", bg: "var(--strong-soft)" },
    watch: { icon: "!", label: "Watch out", color: "var(--accent-ink)", bg: "var(--accent-soft)" },
  }[theme.kind] || { icon: "·", label: "", color: "var(--ink)", bg: "var(--paper-2)" };

  return (
    <div className="card" style={{ padding: 20 }}>
      <div className="row" style={{ alignItems: "center", gap: 10, marginBottom: 8 }}>
        <span style={{
          width: 22, height: 22, borderRadius: 6,
          background: kindMeta.bg, color: kindMeta.color,
          display: "inline-flex", alignItems: "center", justifyContent: "center",
          fontSize: 12, fontWeight: 600,
        }}>{kindMeta.icon}</span>
        <span className="mono" style={{
          fontSize: 10.5, letterSpacing: "0.08em", textTransform: "uppercase",
          color: kindMeta.color, fontWeight: 500,
        }}>
          {kindMeta.label}
        </span>
        <span className="text-faint mono" style={{ fontSize: 10.5, marginLeft: "auto" }}>
          seen in {theme.rounds.map(n => `R${n}`).join(" + ")}
        </span>
      </div>
      <div className="serif" style={{ fontSize: 16, lineHeight: 1.35, letterSpacing: "-0.01em" }}>
        {theme.title}
      </div>
      <p className="text-muted mt-8" style={{ fontSize: 13, lineHeight: 1.6 }}>
        {theme.note}
      </p>
    </div>
  );
}

Object.assign(window, { CompanyScreen });
