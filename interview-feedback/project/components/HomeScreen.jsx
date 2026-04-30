// Home / Dashboard — no numeric dials; qualitative labels + company rounds

function HomeScreen({ setRoute }) {
  const latest = DATA.interviews[0];
  const companies = DATA.companies;
  const activeCompanies = companies.filter(c => c.status === "active");
  const recent = DATA.interviews.slice(0, 5);

  return (
    <div className="page-pad">
      {/* Hero */}
      <div className="row" style={{ alignItems: "flex-start", gap: 32 }}>
        <div className="flex-1">
          <div className="eyebrow mb-12">Yesterday · April 17</div>
          <h1 className="display" style={{ maxWidth: 720 }}>
            You interviewed at <span style={{ fontStyle: "italic" }}>Tilda Research</span> yesterday.
          </h1>
          <p className="lede mt-12" style={{ maxWidth: 580 }}>
            The feedback is ready. Before your final round on Tuesday, the weakest thread was <span style={{ color: "var(--ink)" }}>product case structure</span> — specifically jumping to solutions without clarifying.
          </p>
          <div className="row gap-12 mt-24" style={{ alignItems: "stretch", flexWrap: "wrap" }}>
            <button className="btn btn-accent btn-lg" onClick={() => setRoute({ name: "report", id: latest.id })}>
              Review yesterday's interview  →
            </button>
            <button
              className="btn btn-ghost btn-lg"
              onClick={() => setRoute({ name: "company", id: "tilda" })}
              style={{ flexDirection: "column", alignItems: "flex-start", gap: 2, padding: "12px 18px", lineHeight: 1.25 }}
            >
              <span style={{ fontSize: 15, fontWeight: 500 }}>Open Tilda prep brief</span>
              <span className="text-muted" style={{ fontSize: 12, fontWeight: 400 }}>R1 + R2 patterns · R3 likely questions</span>
            </button>
            <button
              className="btn btn-plain btn-lg"
              onClick={() => setRoute({ name: "new" })}
              style={{ flexDirection: "column", alignItems: "flex-start", gap: 2, padding: "12px 18px", lineHeight: 1.25 }}
            >
              <span style={{ fontSize: 15, fontWeight: 500 }}>Record a new one</span>
              <span className="text-faint" style={{ fontSize: 12, fontWeight: 400 }}>Or upload an existing recording</span>
            </button>
          </div>
        </div>

        {/* Session card — qualitative, no numeric dial */}
        <div className="card" style={{ width: 320, padding: 24, flexShrink: 0 }}>
          <div className="eyebrow mb-16">Yesterday's session</div>
          <div className="serif" style={{ fontSize: 19, lineHeight: 1.25, letterSpacing: "-0.015em" }}>
            {latest.role}
          </div>
          <div className="text-muted mt-4" style={{ fontSize: 13 }}>
            {latest.company} · {fmtMin(latest.duration)} · Round 2 of 3
          </div>
          <div className="mt-14">
            <Badge label={latest.label}>{labelText(latest.label)}</Badge>
          </div>
          <div className="mt-20">
            <SignalBars signals={latest.signals} />
          </div>
          <button className="btn btn-ghost mt-20" style={{ width: "100%", justifyContent: "center" }}
            onClick={() => setRoute({ name: "report", id: latest.id })}>
            Open question-by-question →
          </button>
        </div>
      </div>

      {/* Companies — active pipelines with rounds stitched */}
      <div className="row mt-40 mb-16" style={{ alignItems: "baseline", justifyContent: "space-between" }}>
        <h2 className="section">Companies you're interviewing at</h2>
        <button className="btn btn-plain" style={{ fontSize: 13 }}>+ Add company</button>
      </div>
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(340px, 1fr))", gap: 12 }}>
        {activeCompanies.map(c => (
          <CompanyCard key={c.id} company={c} onOpen={() => setRoute({ name: "company", id: c.id })} />
        ))}
      </div>

      {/* Stats row — same content but textual */}
      <div className="mt-40" style={{ display: "grid", gridTemplateColumns: "repeat(4, 1fr)", gap: 12 }}>
        {[
          { eyebrow: "Sessions", big: DATA.stats.total, sub: "since Feb 14" },
          { eyebrow: "Companies", big: companies.length, sub: activeCompanies.length + " active pipelines" },
          { eyebrow: "Strongest", big: "Behavioural", sub: "across 18 questions", small: true },
          { eyebrow: "Needs most work", big: "Product case", sub: "across 12 questions", small: true },
        ].map((s, i) => (
          <div key={i} className="card" style={{ padding: 20 }}>
            <div className="eyebrow mb-8">{s.eyebrow}</div>
            <div className="serif" style={{ fontSize: s.small ? 22 : 34, lineHeight: 1.1, letterSpacing: "-0.02em" }}>
              {s.big}
            </div>
            <div className="text-muted mt-8" style={{ fontSize: 12.5 }}>{s.sub}</div>
          </div>
        ))}
      </div>

      {/* Recent — minus the dials */}
      <div className="row mt-40 mb-16" style={{ alignItems: "baseline", justifyContent: "space-between" }}>
        <h2 className="section">Recent interviews</h2>
        <button className="btn btn-plain" onClick={() => setRoute({ name: "history" })}>See all 21 →</button>
      </div>
      <div className="card-flat" style={{ overflow: "hidden" }}>
        {recent.map((iv, i) => (
          <button
            key={iv.id}
            onClick={() => setRoute({ name: "report", id: iv.id })}
            style={{
              width: "100%", display: "flex", alignItems: "center", gap: 20,
              padding: "18px 22px", textAlign: "left",
              borderBottom: i < recent.length - 1 ? "1px solid var(--line)" : "none",
              background: "transparent", transition: "background 0.1s",
            }}
            onMouseEnter={e => e.currentTarget.style.background = "var(--card)"}
            onMouseLeave={e => e.currentTarget.style.background = "transparent"}
          >
            <div style={{ flex: 1 }}>
              <div className="row gap-8" style={{ alignItems: "baseline" }}>
                <span className="serif" style={{ fontSize: 17, letterSpacing: "-0.01em" }}>{iv.role}</span>
                <span className="text-muted" style={{ fontSize: 13 }}>at {iv.company}</span>
              </div>
              <div className="row gap-12 mt-6 text-muted" style={{ fontSize: 12.5, alignItems: "center" }}>
                <Badge label={iv.label}>{labelText(iv.label)}</Badge>
                <span>{iv.questions} questions</span>
                <span>·</span>
                <span>{fmtMin(iv.duration)}</span>
                <span>·</span>
                <span>{iv.date}</span>
              </div>
            </div>
            <span className="text-faint mono" style={{ fontSize: 18 }}>→</span>
          </button>
        ))}
      </div>
    </div>
  );
}

// ---------- Company card ----------
function CompanyCard({ company, onOpen }) {
  const done = company.rounds.filter(r => r.id);
  const upcoming = company.rounds.find(r => !r.id);
  const maxRounds = company.rounds.length;

  return (
    <div
      className="card"
      onClick={onOpen}
      style={{ padding: 22, cursor: "pointer", transition: "transform 0.1s, border-color 0.1s" }}
      onMouseEnter={e => { e.currentTarget.style.borderColor = "var(--ink)"; }}
      onMouseLeave={e => { e.currentTarget.style.borderColor = "var(--line)"; }}
    >
      <div className="row" style={{ justifyContent: "space-between", alignItems: "flex-start" }}>
        <div style={{ flex: 1 }}>
          <div className="serif" style={{ fontSize: 20, lineHeight: 1.2, letterSpacing: "-0.015em" }}>
            {company.name}
          </div>
          <div className="text-muted mt-4" style={{ fontSize: 13 }}>
            {company.role}
          </div>
        </div>
        <span className="text-faint mono" style={{ fontSize: 16 }}>→</span>
      </div>

      {/* Round pips */}
      <div className="row gap-6 mt-16" style={{ alignItems: "center" }}>
        {company.rounds.map((r, i) => {
          const done = !!r.id;
          const up = r.label === "upcoming";
          return (
            <div key={i} style={{ display: "flex", alignItems: "center", gap: 6 }}>
              <div style={{
                width: 26, height: 26, borderRadius: "50%",
                background: done ? "var(--accent-soft)" : up ? "transparent" : "var(--paper-2)",
                border: done ? "1px solid var(--accent-soft)" :
                        up ? "1px dashed var(--line-2)" : "1px solid var(--line)",
                display: "flex", alignItems: "center", justifyContent: "center",
                fontSize: 11, color: done ? "var(--accent-ink)" : "var(--faint)",
                fontFamily: "'Source Serif 4', serif",
              }}>
                {r.n}
              </div>
              {i < company.rounds.length - 1 && (
                <div style={{
                  width: 20, height: 1,
                  background: done && company.rounds[i + 1].id ? "var(--accent-soft)" : "var(--line)",
                }} />
              )}
            </div>
          );
        })}
        <span className="text-faint mono" style={{ fontSize: 11, marginLeft: "auto" }}>
          {done.length} / {maxRounds}
        </span>
      </div>

      {/* Latest round summary */}
      {done.length > 0 && (
        <div style={{
          marginTop: 16, padding: "12px 14px",
          background: "var(--paper-2)", borderRadius: 10,
          border: "1px solid var(--line)",
        }}>
          <div className="eyebrow" style={{ marginBottom: 4 }}>Last round</div>
          <div className="row" style={{ alignItems: "center", gap: 10 }}>
            <Badge label={done[done.length - 1].label}>{labelText(done[done.length - 1].label)}</Badge>
            <span className="text-muted" style={{ fontSize: 12.5 }}>
              R{done[done.length - 1].n} · {done[done.length - 1].date}
            </span>
          </div>
        </div>
      )}

      {/* Next */}
      {upcoming && (
        <div className="row mt-12" style={{ alignItems: "center", gap: 8 }}>
          <span className="mono" style={{
            fontSize: 10, color: "var(--accent)",
            background: "var(--accent-soft)", padding: "2px 7px", borderRadius: 4,
            letterSpacing: "0.06em", textTransform: "uppercase",
          }}>Next</span>
          <span style={{ fontSize: 13, color: "var(--ink)" }}>
            {company.nextRound.label}
          </span>
          <span className="text-faint" style={{ fontSize: 12, marginLeft: "auto" }}>
            {company.nextRound.when.replace(" · ", " ")}
          </span>
        </div>
      )}
    </div>
  );
}

window.HomeScreen = HomeScreen;
