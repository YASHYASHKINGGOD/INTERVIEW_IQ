import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import TopNav from '../components/TopNav'

type SessionSummary = {
  session_id: string
  session_name: string
  role: string
  company: string
  date: string
  created_at: string
  status: string
  has_report: boolean
  overall_score: number | null
  question_count: number | null
  duration_seconds: number
}

function scoreLabel(s: number) {
  if (s >= 80) return 'Strong'
  if (s >= 65) return 'Good'
  if (s >= 45) return 'Needs work'
  return 'Weak'
}
function badgeCls(s: number) {
  if (s >= 80) return 'badge-strong'
  if (s >= 65) return 'badge-good'
  if (s >= 45) return 'badge-needs'
  return 'badge-weak'
}
function fmtMin(sec: number) {
  if (!sec) return '—'
  return Math.round(sec / 60) + ' min'
}

export default function Home() {
  const navigate = useNavigate()
  const [sessions, setSessions] = useState<SessionSummary[]>([])
  const [loading, setLoading] = useState(true)
  const [confirmId, setConfirmId] = useState<string | null>(null)

  useEffect(() => {
    window.api.sessions.list()
      .then(data => setSessions(data.sessions ?? []))
      .catch(() => setSessions([]))
      .finally(() => setLoading(false))
  }, [])

  async function handleDelete(sessionId: string) {
    await window.api.sessions.delete(sessionId)
    setSessions(prev => prev.filter(s => s.session_id !== sessionId))
    setConfirmId(null)
  }

  const recent = [...sessions].sort((a, b) => b.created_at.localeCompare(a.created_at))

  return (
    <div className="app-shell">
      <div className="titlebar" />
      <TopNav />

      <div className="page-content">
        <div className="page-inner">

          <div className="eyebrow mb-8">Home</div>
          <h1 className="display" style={{ fontSize: 36, marginBottom: 32 }}>
            {sessions.length > 0
              ? `${sessions.length} interviews recorded.`
              : 'No interviews yet.'}
          </h1>

          {loading && <p style={{ color: 'var(--muted)', fontSize: 14 }}>Loading…</p>}

          {!loading && sessions.length === 0 && (
            <div className="card" style={{ padding: '36px 24px', textAlign: 'center' }}>
              <div className="eyebrow mb-8">No sessions yet</div>
              <p style={{ color: 'var(--muted)', fontSize: 14 }}>Record your first interview to get question-level feedback.</p>
              <button className="btn btn-accent no-drag mt-16" onClick={() => navigate('/new')}>+ Record interview</button>
            </div>
          )}

          {recent.length > 0 && (
            <>
              <div className="row mb-16" style={{ alignItems: 'baseline', justifyContent: 'space-between' }}>
                <h2 className="section-heading">All interviews</h2>
              </div>

              <div className="card-flat">
                {/* Table header */}
                <div className="row" style={{ padding: '9px 22px', borderBottom: '1px solid var(--line)', background: 'var(--paper-2)' }}>
                  {['Role / Session', 'Company', 'Score', 'Questions', 'Duration', 'Date', ''].map((h, i) => (
                    <div key={i} className="eyebrow" style={{
                      flex: i === 0 ? 2 : i === 6 ? 0 : 1,
                      fontSize: 10,
                      minWidth: i === 6 ? 32 : undefined,
                    }}>{h}</div>
                  ))}
                </div>

                {recent.map((iv, i) => (
                  <div
                    key={iv.session_id}
                    style={{
                      display: 'flex', alignItems: 'center',
                      borderBottom: i < recent.length - 1 ? '1px solid var(--line)' : 'none',
                      background: confirmId === iv.session_id ? 'var(--weak-soft)' : 'transparent',
                      transition: 'background 0.1s',
                    }}
                    onMouseEnter={e => { if (confirmId !== iv.session_id) e.currentTarget.style.background = 'var(--card)' }}
                    onMouseLeave={e => { if (confirmId !== iv.session_id) e.currentTarget.style.background = 'transparent' }}
                  >
                    <button
                      className="no-drag"
                      onClick={() => confirmId ? null : navigate(iv.has_report ? `/report/${iv.session_id}` : `/processing/${iv.session_id}`)}
                      style={{
                        flex: 1, display: 'flex', alignItems: 'center',
                        padding: '15px 0 15px 22px',
                        textAlign: 'left', background: 'transparent', cursor: confirmId ? 'default' : 'pointer',
                      }}
                    >
                      <div style={{ flex: 2 }}>
                        <div style={{ fontFamily: 'var(--font-serif)', fontSize: 15, letterSpacing: '-0.01em' }}>
                          {iv.role || iv.session_name || '—'}
                        </div>
                      </div>
                      <div style={{ flex: 1, fontSize: 13, color: 'var(--ink-2)' }}>
                        {iv.company || '—'}
                      </div>
                      <div style={{ flex: 1 }}>
                        {iv.overall_score !== null
                          ? <span className={`badge ${badgeCls(iv.overall_score)}`}>{scoreLabel(iv.overall_score)}</span>
                          : <span className="badge badge-neutral">{iv.status}</span>
                        }
                      </div>
                      <div style={{ flex: 1, fontSize: 12, color: 'var(--muted)', fontFamily: 'var(--font-mono)' }}>
                        {iv.question_count !== null ? `${iv.question_count}q` : '—'}
                      </div>
                      <div style={{ flex: 1, fontSize: 12, color: 'var(--muted)', fontFamily: 'var(--font-mono)' }}>
                        {fmtMin(iv.duration_seconds)}
                      </div>
                      <div style={{ flex: 1, fontSize: 12, color: 'var(--muted)' }}>{iv.date}</div>
                    </button>

                    <div className="row gap-6 no-drag" style={{ padding: '0 14px 0 8px', flexShrink: 0 }}>
                      {confirmId === iv.session_id ? (
                        <>
                          <span style={{ fontSize: 12, color: 'var(--weak)', marginRight: 4 }}>Delete?</span>
                          <button
                            onClick={() => handleDelete(iv.session_id)}
                            style={{ fontSize: 11, padding: '4px 10px', borderRadius: 6, cursor: 'pointer', background: 'var(--weak)', color: '#fff', border: 'none', fontWeight: 500 }}
                          >
                            Yes, delete
                          </button>
                          <button
                            onClick={() => setConfirmId(null)}
                            style={{ fontSize: 11, padding: '4px 8px', borderRadius: 6, cursor: 'pointer', background: 'transparent', border: '1px solid var(--line)', color: 'var(--muted)' }}
                          >
                            Cancel
                          </button>
                        </>
                      ) : (
                        <button
                          onClick={e => { e.stopPropagation(); setConfirmId(iv.session_id) }}
                          title="Delete recording"
                          style={{
                            width: 28, height: 28, borderRadius: 6, display: 'flex', alignItems: 'center', justifyContent: 'center',
                            background: 'transparent', border: '1px solid transparent', color: 'var(--faint)',
                            cursor: 'pointer', fontSize: 13, transition: 'all 0.1s',
                          }}
                          onMouseEnter={e => { e.currentTarget.style.color = 'var(--weak)'; e.currentTarget.style.borderColor = 'var(--weak)'; e.currentTarget.style.background = 'var(--weak-soft)' }}
                          onMouseLeave={e => { e.currentTarget.style.color = 'var(--faint)'; e.currentTarget.style.borderColor = 'transparent'; e.currentTarget.style.background = 'transparent' }}
                        >
                          ␡
                        </button>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </>
          )}

        </div>
      </div>
    </div>
  )
}
