import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import TopNav from '../components/TopNav'

// ── Types ────────────────────────────────────────────────────
type SessionMeta = {
  session_id: string
  session_name: string
  role: string
  company: string
  date: string
  created_at: string
  has_report: boolean
  overall_score: number | null
}

type QuestionRow = {
  session_id: string
  company: string
  role: string
  date: string
  created_at: string
  thread_id: number
  question_type: string
  question_text: string
  score: number
  score_label: string
}

// ── Helpers ──────────────────────────────────────────────────
function fmtType(t: string) {
  return t.replace(/_/g, ' ').replace(/\b\w/g, c => c.toUpperCase())
}
function scoreColor(s: number) {
  if (s >= 80) return 'var(--strong)'
  if (s >= 65) return 'var(--accent)'
  if (s >= 45) return 'var(--needs)'
  return 'var(--weak)'
}
function badgeCls(s: number) {
  if (s >= 80) return 'badge-strong'
  if (s >= 65) return 'badge-good'
  if (s >= 45) return 'badge-needs'
  return 'badge-weak'
}
function scoreLabel(s: number) {
  if (s >= 80) return 'Strong'
  if (s >= 65) return 'Good'
  if (s >= 45) return 'Needs work'
  return 'Weak'
}

// ── Sub-components ───────────────────────────────────────────
function ScoreBar({ score, max = 100 }: { score: number; max?: number }) {
  const pct = Math.round((score / max) * 100)
  const color = scoreColor(score)
  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 10, flex: 1 }}>
      <div style={{ flex: 1, height: 5, background: 'var(--line)', borderRadius: 3, position: 'relative' }}>
        <div style={{ position: 'absolute', left: 0, top: 0, bottom: 0, width: `${pct}%`, background: color, borderRadius: 3 }} />
      </div>
      <span style={{ fontSize: 12, color, fontFamily: 'var(--font-mono)', minWidth: 26, textAlign: 'right' }}>{score}</span>
    </div>
  )
}

// ── Main ─────────────────────────────────────────────────────
export default function Progress() {
  const navigate = useNavigate()
  const [questions, setQuestions] = useState<QuestionRow[]>([])
  const [sessions, setSessions] = useState<SessionMeta[]>([])
  const [loading, setLoading] = useState(true)

  // Filters
  const [filterType, setFilterType] = useState('all')
  const [filterCompany, setFilterCompany] = useState('all')
  const [view, setView] = useState<'type' | 'company'>('type')

  useEffect(() => {
    window.api.sessions.list().then(async data => {
      const all = (data.sessions ?? []) as SessionMeta[]
      setSessions(all)
      const withReport = all.filter(s => s.has_report)

      const reports = await Promise.allSettled(
        withReport.map(s => window.api.report.get(s.session_id))
      )

      const rows: QuestionRow[] = []
      reports.forEach((res, i) => {
        if (res.status !== 'fulfilled') return
        const r = res.value as { questions?: Array<{ thread_id: number; question_type: string; question_text: string; score: number; score_label: string }> }
        const meta = withReport[i]
        for (const q of r.questions ?? []) {
          rows.push({
            session_id: meta.session_id,
            company: meta.company || 'Unknown',
            role: meta.role || meta.session_name || 'Unknown role',
            date: meta.date,
            created_at: meta.created_at,
            thread_id: q.thread_id,
            question_type: q.question_type,
            question_text: q.question_text,
            score: q.score,
            score_label: q.score_label,
          })
        }
      })

      setQuestions(rows)
    }).finally(() => setLoading(false))
  }, [])

  const allTypes = Array.from(new Set(questions.map(q => q.question_type))).sort()
  const allCompanies = Array.from(new Set(questions.map(q => q.company))).sort()

  const filtered = questions.filter(q => {
    if (filterType !== 'all' && q.question_type !== filterType) return false
    if (filterCompany !== 'all' && q.company !== filterCompany) return false
    return true
  })

  // Aggregate: by type
  const byType = allTypes.map(type => {
    const qs = questions.filter(q => q.question_type === type)
    const avg = qs.length ? Math.round(qs.reduce((a, q) => a + q.score, 0) / qs.length) : 0
    return { type, count: qs.length, avg, qs }
  }).sort((a, b) => b.count - a.count)

  // Aggregate: by company → rounds
  const byCompany = allCompanies.map(company => {
    const companyQs = questions.filter(q => q.company === company)
    // Group into rounds (sessions) sorted by date
    const sessionIds = Array.from(new Set(companyQs.map(q => q.session_id)))
    const rounds = sessionIds.map(sid => {
      const roundQs = companyQs.filter(q => q.session_id === sid)
      const meta = sessions.find(s => s.session_id === sid)
      return {
        session_id: sid,
        role: meta?.role || 'Unknown role',
        date: meta?.date || '',
        created_at: meta?.created_at || '',
        questions: roundQs,
        avg: roundQs.length ? Math.round(roundQs.reduce((a, q) => a + q.score, 0) / roundQs.length) : 0,
      }
    }).sort((a, b) => a.created_at.localeCompare(b.created_at))

    const allScores = companyQs.map(q => q.score)
    const avg = allScores.length ? Math.round(allScores.reduce((a, b) => a + b, 0) / allScores.length) : 0
    return { company, rounds, avg, count: companyQs.length }
  })

  // Stats
  const sessionsWithReport = sessions.filter(s => s.has_report)
  const overallAvg = questions.length
    ? Math.round(questions.reduce((a, q) => a + q.score, 0) / questions.length)
    : null

  return (
    <div className="app-shell">
      <div className="titlebar" />
      <TopNav />

      <div className="page-content">
        <div className="page-inner">

          <div className="eyebrow mb-8">Progress</div>
          <h1 className="display" style={{ fontSize: 36 }}>
            {questions.length} questions across {sessionsWithReport.length} interviews.
          </h1>
          <p className="lede mt-12" style={{ maxWidth: 540 }}>
            Every question you've answered, broken down by topic, type, company, and round.
          </p>

          {/* Stats row */}
          <div className="mt-32" style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 12 }}>
            {[
              { eyebrow: 'Total questions', big: String(questions.length), sub: 'across all sessions' },
              { eyebrow: 'Question types', big: String(allTypes.length), sub: 'distinct categories' },
              { eyebrow: 'Companies', big: String(allCompanies.length), sub: 'interviewed at' },
              { eyebrow: 'Avg score', big: overallAvg !== null ? String(overallAvg) : '—', sub: 'across all questions' },
            ].map((s, i) => (
              <div key={i} className="card" style={{ padding: 20 }}>
                <div className="eyebrow mb-8">{s.eyebrow}</div>
                <div style={{ fontFamily: 'var(--font-serif)', fontSize: 32, lineHeight: 1.1, letterSpacing: '-0.02em' }}>{s.big}</div>
                <div style={{ fontSize: 12.5, color: 'var(--muted)', marginTop: 8 }}>{s.sub}</div>
              </div>
            ))}
          </div>

          {loading && <p style={{ color: 'var(--muted)', marginTop: 32, fontSize: 14 }}>Loading reports…</p>}

          {!loading && questions.length === 0 && (
            <div className="card mt-32" style={{ padding: '36px 24px', textAlign: 'center' }}>
              <div className="eyebrow mb-8">No data yet</div>
              <p style={{ color: 'var(--muted)', fontSize: 14 }}>Complete at least one interview and generate a report to see breakdowns here.</p>
              <button className="btn btn-accent no-drag mt-16" onClick={() => navigate('/new')}>+ Record interview</button>
            </div>
          )}

          {!loading && questions.length > 0 && (
            <>
              {/* View toggle + filters */}
              <div className="row mt-32 mb-16" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 12 }}>
                <div className="row gap-4 no-drag">
                  <button
                    onClick={() => setView('type')}
                    className="btn btn-sm"
                    style={{ background: view === 'type' ? 'var(--ink)' : 'transparent', color: view === 'type' ? 'var(--paper)' : 'var(--muted)', border: view === 'type' ? '1px solid var(--ink)' : '1px solid var(--line)' }}
                  >By topic</button>
                  <button
                    onClick={() => setView('company')}
                    className="btn btn-sm"
                    style={{ background: view === 'company' ? 'var(--ink)' : 'transparent', color: view === 'company' ? 'var(--paper)' : 'var(--muted)', border: view === 'company' ? '1px solid var(--ink)' : '1px solid var(--line)' }}
                  >By company</button>
                </div>

                <div className="row gap-8 no-drag">
                  {view === 'company' && (
                    <select
                      className="input"
                      value={filterType}
                      onChange={e => setFilterType(e.target.value)}
                      style={{ padding: '6px 10px', fontSize: 12.5, height: 32 }}
                    >
                      <option value="all">All types</option>
                      {allTypes.map(t => <option key={t} value={t}>{fmtType(t)}</option>)}
                    </select>
                  )}
                  {view === 'type' && (
                    <select
                      className="input"
                      value={filterCompany}
                      onChange={e => setFilterCompany(e.target.value)}
                      style={{ padding: '6px 10px', fontSize: 12.5, height: 32 }}
                    >
                      <option value="all">All companies</option>
                      {allCompanies.map(c => <option key={c} value={c}>{c}</option>)}
                    </select>
                  )}
                </div>
              </div>

              {/* ── BY TOPIC view ── */}
              {view === 'type' && (
                <div className="col gap-16">
                  {/* Type summary cards */}
                  <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: 10 }}>
                    {byType.map(bt => (
                      <div key={bt.type} className="card" style={{ padding: 16 }}>
                        <div className="eyebrow mb-6" style={{ fontSize: 9 }}>{fmtType(bt.type)}</div>
                        <div className="row gap-10" style={{ alignItems: 'baseline' }}>
                          <span style={{ fontFamily: 'var(--font-serif)', fontSize: 28, lineHeight: 1, color: scoreColor(bt.avg) }}>{bt.avg}</span>
                          <span style={{ fontSize: 12, color: 'var(--muted)' }}>avg · {bt.count}q</span>
                        </div>
                        <div style={{ marginTop: 10 }}>
                          <div style={{ height: 4, background: 'var(--line)', borderRadius: 2 }}>
                            <div style={{ height: 4, width: `${bt.avg}%`, background: scoreColor(bt.avg), borderRadius: 2 }} />
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>

                  {/* Question list per type */}
                  {byType.map(bt => {
                    const visibleQs = (filterCompany === 'all' ? bt.qs : bt.qs.filter(q => q.company === filterCompany))
                      .sort((a, b) => b.created_at.localeCompare(a.created_at))
                    if (!visibleQs.length) return null
                    return (
                      <div key={bt.type} className="card-flat">
                        {/* Section header */}
                        <div className="row" style={{ padding: '12px 22px', background: 'var(--paper-2)', borderBottom: '1px solid var(--line)', justifyContent: 'space-between', alignItems: 'center' }}>
                          <div className="row gap-12" style={{ alignItems: 'baseline' }}>
                            <span style={{ fontFamily: 'var(--font-serif)', fontSize: 17, letterSpacing: '-0.01em' }}>{fmtType(bt.type)}</span>
                            <span style={{ fontSize: 12, color: 'var(--muted)' }}>{visibleQs.length} question{visibleQs.length !== 1 ? 's' : ''}</span>
                          </div>
                          <div className="row gap-8" style={{ alignItems: 'center' }}>
                            <span style={{ fontSize: 11, color: 'var(--muted)' }}>avg</span>
                            <span style={{ fontFamily: 'var(--font-mono)', fontSize: 13, color: scoreColor(bt.avg), fontWeight: 600 }}>{bt.avg}</span>
                          </div>
                        </div>

                        {/* Question rows */}
                        {visibleQs.map((q, i) => (
                          <button
                            key={`${q.session_id}-${q.thread_id}`}
                            className="no-drag"
                            onClick={() => navigate(`/report/${q.session_id}`)}
                            style={{
                              width: '100%', display: 'flex', alignItems: 'center', gap: 16,
                              padding: '13px 22px',
                              borderBottom: i < visibleQs.length - 1 ? '1px solid var(--line)' : 'none',
                              textAlign: 'left', background: 'transparent', transition: 'background 0.1s', cursor: 'pointer',
                            }}
                            onMouseEnter={e => (e.currentTarget.style.background = 'var(--card)')}
                            onMouseLeave={e => (e.currentTarget.style.background = 'transparent')}
                          >
                            <span className="mono" style={{ fontSize: 10, color: 'var(--faint)', minWidth: 20 }}>Q{q.thread_id}</span>
                            <div style={{ flex: 1, minWidth: 0 }}>
                              <div style={{ fontSize: 13.5, lineHeight: 1.4, color: 'var(--ink)', marginBottom: 4 }}>
                                {q.question_text}
                              </div>
                              <div className="row gap-8" style={{ fontSize: 11.5, color: 'var(--muted)' }}>
                                <span style={{ fontStyle: 'italic' }}>{q.company}</span>
                                <span>·</span>
                                <span>{q.role}</span>
                                <span>·</span>
                                <span>{q.date}</span>
                              </div>
                            </div>
                            <span className={`badge ${badgeCls(q.score)}`} style={{ fontSize: 10.5, flexShrink: 0 }}>
                              {scoreLabel(q.score)} · {q.score}
                            </span>
                          </button>
                        ))}
                      </div>
                    )
                  })}
                </div>
              )}

              {/* ── BY COMPANY view ── */}
              {view === 'company' && (
                <div className="col gap-20">
                  {byCompany.map(c => (
                    <div key={c.company} className="card-flat">
                      {/* Company header */}
                      <div style={{ padding: '16px 22px', background: 'var(--paper-2)', borderBottom: '1px solid var(--line)' }}>
                        <div className="row" style={{ justifyContent: 'space-between', alignItems: 'baseline' }}>
                          <div>
                            <span style={{ fontFamily: 'var(--font-serif)', fontSize: 19, letterSpacing: '-0.01em' }}>{c.company}</span>
                            <span style={{ fontSize: 12.5, color: 'var(--muted)', marginLeft: 12 }}>
                              {c.rounds.length} round{c.rounds.length !== 1 ? 's' : ''} · {c.count} questions
                            </span>
                          </div>
                          <span style={{ fontFamily: 'var(--font-mono)', fontSize: 14, color: scoreColor(c.avg), fontWeight: 600 }}>
                            avg {c.avg}
                          </span>
                        </div>

                        {/* Round progress bars */}
                        <div className="row gap-6 mt-12" style={{ alignItems: 'flex-end' }}>
                          {c.rounds.map((r, i) => (
                            <div key={r.session_id} style={{ flex: 1, display: 'flex', flexDirection: 'column', gap: 4 }}>
                              <div style={{ height: 4, background: scoreColor(r.avg), borderRadius: 2, opacity: 0.85 }} />
                              <span style={{ fontSize: 10, color: 'var(--faint)', fontFamily: 'var(--font-mono)' }}>R{i + 1}</span>
                            </div>
                          ))}
                        </div>
                      </div>

                      {/* Rounds */}
                      {c.rounds.map((round, ri) => {
                        const visibleQs = filterType === 'all'
                          ? round.questions
                          : round.questions.filter(q => q.question_type === filterType)
                        if (!visibleQs.length) return null
                        return (
                          <div key={round.session_id}>
                            {/* Round header */}
                            <div className="row" style={{
                              padding: '10px 22px', background: 'var(--paper)',
                              borderBottom: '1px solid var(--line)', alignItems: 'center', gap: 12,
                              justifyContent: 'space-between',
                            }}>
                              <div className="row gap-10" style={{ alignItems: 'center' }}>
                                <span className="mono" style={{ fontSize: 10, color: 'var(--faint)', background: 'var(--paper-2)', padding: '2px 6px', borderRadius: 4 }}>
                                  Round {ri + 1}
                                </span>
                                <span style={{ fontSize: 13, color: 'var(--ink-2)' }}>{round.role}</span>
                                <span style={{ fontSize: 12, color: 'var(--muted)' }}>· {round.date}</span>
                              </div>
                              <div className="row gap-8">
                                <ScoreBar score={round.avg} />
                                <button
                                  className="btn btn-plain btn-sm no-drag"
                                  style={{ fontSize: 11 }}
                                  onClick={() => navigate(`/report/${round.session_id}`)}
                                >
                                  View report →
                                </button>
                              </div>
                            </div>

                            {/* Question rows */}
                            {visibleQs.map((q, qi) => (
                              <button
                                key={`${q.session_id}-${q.thread_id}`}
                                className="no-drag"
                                onClick={() => navigate(`/report/${q.session_id}`)}
                                style={{
                                  width: '100%', display: 'flex', alignItems: 'center', gap: 14,
                                  padding: '12px 22px 12px 36px',
                                  borderBottom: qi < visibleQs.length - 1 ? '1px solid var(--line)' : 'none',
                                  textAlign: 'left', background: 'transparent', transition: 'background 0.1s', cursor: 'pointer',
                                }}
                                onMouseEnter={e => (e.currentTarget.style.background = 'var(--card)')}
                                onMouseLeave={e => (e.currentTarget.style.background = 'transparent')}
                              >
                                <span className="mono" style={{ fontSize: 10, color: 'var(--faint)', minWidth: 20 }}>Q{q.thread_id}</span>
                                <div style={{ flex: 1, minWidth: 0 }}>
                                  <div style={{ fontSize: 13, lineHeight: 1.4, color: 'var(--ink)' }}>{q.question_text}</div>
                                  <span className="badge badge-neutral" style={{ fontSize: 10, marginTop: 5, display: 'inline-block' }}>{fmtType(q.question_type)}</span>
                                </div>
                                <span className={`badge ${badgeCls(q.score)}`} style={{ fontSize: 10.5, flexShrink: 0 }}>
                                  {scoreLabel(q.score)} · {q.score}
                                </span>
                              </button>
                            ))}
                          </div>
                        )
                      })}
                    </div>
                  ))}
                </div>
              )}
            </>
          )}

        </div>
      </div>
    </div>
  )
}
