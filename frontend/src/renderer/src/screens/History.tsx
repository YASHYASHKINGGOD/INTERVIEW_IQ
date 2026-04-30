import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import TopNav from '../components/TopNav'

type SessionSummary = {
  session_id: string
  session_name: string
  role: string
  company: string
  date: string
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

export default function History() {
  const navigate = useNavigate()
  const [sessions, setSessions] = useState<SessionSummary[]>([])
  const [loading, setLoading] = useState(true)
  const [filter, setFilter] = useState('all')
  const [search, setSearch] = useState('')
  const [confirmId, setConfirmId] = useState<string | null>(null)
  const [deleting, setDeleting] = useState<string | null>(null)

  useEffect(() => {
    window.api.sessions.list()
      .then(data => setSessions(data.sessions ?? []))
      .catch(() => setSessions([]))
      .finally(() => setLoading(false))
  }, [])

  async function handleDelete(sessionId: string) {
    setDeleting(sessionId)
    try {
      await window.api.sessions.delete(sessionId)
      setSessions(prev => prev.filter(s => s.session_id !== sessionId))
    } finally {
      setDeleting(null)
      setConfirmId(null)
    }
  }

  const filtered = sessions.filter(s => {
    if (filter !== 'all' && s.overall_score !== null) {
      if (filter === 'strong' && s.overall_score < 80) return false
      if (filter === 'good' && (s.overall_score < 65 || s.overall_score >= 80)) return false
      if (filter === 'needs' && (s.overall_score < 45 || s.overall_score >= 65)) return false
      if (filter === 'weak' && s.overall_score >= 45) return false
    }
    if (search) {
      const q = search.toLowerCase()
      return (s.role + s.company + s.session_name).toLowerCase().includes(q)
    }
    return true
  })

  return (
    <div className="app-shell">
      <div className="titlebar" />
      <TopNav />

      <div className="page-content">
        <div className="page-inner">

          <div className="eyebrow mb-8">History</div>
          <h1 className="display" style={{ fontSize: 38 }}>
            {sessions.length} interviews{sessions.length > 0 ? ', ' + Math.round(sessions.reduce((a, s) => a + s.duration_seconds, 0) / 3600) + ' hours of tape.' : '.'}
          </h1>
          <p className="lede mt-12" style={{ maxWidth: 540 }}>
            Your complete archive. Every report stays local, searchable forever.
          </p>

          <div className="row mt-32 mb-16" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 12 }}>
            <div className="row gap-4 no-drag">
              {[['all', 'All'], ['strong', 'Strong'], ['good', 'Good'], ['needs', 'Needs work'], ['weak', 'Weak']].map(([k, l]) => (
                <button
                  key={k}
                  onClick={() => setFilter(k)}
                  className="btn btn-sm"
                  style={{
                    background: filter === k ? 'var(--ink)' : 'transparent',
                    color: filter === k ? 'var(--paper)' : 'var(--muted)',
                    border: filter === k ? '1px solid var(--ink)' : '1px solid var(--line)',
                  }}
                >
                  {l}
                </button>
              ))}
            </div>
            <input
              className="input no-drag"
              placeholder="Search by role, company…"
              value={search}
              onChange={e => setSearch(e.target.value)}
              style={{ width: 260, padding: '7px 12px', fontSize: 13 }}
            />
          </div>

          {loading && <p style={{ color: 'var(--muted)' }}>Loading…</p>}

          {!loading && (
            <div className="card-flat">
              {/* Header row — extra col for delete */}
              <div className="row" style={{ padding: '9px 22px', borderBottom: '1px solid var(--line)', background: 'var(--paper-2)' }}>
                {['Company', 'Role', 'Score', 'Duration', 'Date', ''].map((h, i) => (
                  <div key={i} className="eyebrow" style={{ flex: i < 2 ? 1.5 : i === 5 ? 0 : 1, fontSize: 10, minWidth: i === 5 ? 32 : undefined }}>{h}</div>
                ))}
              </div>

              {filtered.length === 0 && (
                <div style={{ padding: '24px 22px', color: 'var(--muted)', fontSize: 14 }}>No results.</div>
              )}

              {filtered.map((iv, i) => (
                <div
                  key={iv.session_id}
                  style={{
                    display: 'flex', alignItems: 'center',
                    borderBottom: i < filtered.length - 1 ? '1px solid var(--line)' : 'none',
                    transition: 'background 0.1s',
                    background: confirmId === iv.session_id ? 'var(--weak-soft)' : 'transparent',
                    position: 'relative',
                  }}
                  onMouseEnter={e => { if (confirmId !== iv.session_id) e.currentTarget.style.background = 'var(--card)' }}
                  onMouseLeave={e => { if (confirmId !== iv.session_id) e.currentTarget.style.background = 'transparent' }}
                >
                  {/* Main clickable area */}
                  <button
                    className="no-drag"
                    onClick={() => confirmId ? null : navigate(iv.has_report ? `/report/${iv.session_id}` : `/processing/${iv.session_id}`)}
                    style={{
                      flex: 1, display: 'flex', alignItems: 'center',
                      padding: '15px 0 15px 22px',
                      textAlign: 'left', background: 'transparent', cursor: confirmId ? 'default' : 'pointer',
                    }}
                  >
                    <div style={{ flex: 1.5 }}>
                      <div style={{ fontFamily: 'var(--font-serif)', fontSize: 16, letterSpacing: '-0.01em' }}>
                        {iv.company || '—'}
                      </div>
                    </div>
                    <div style={{ flex: 1.5, fontSize: 13, color: 'var(--ink-2)' }}>
                      {iv.role || iv.session_name || '—'}
                    </div>
                    <div style={{ flex: 1 }}>
                      {iv.overall_score !== null
                        ? <span className={`badge ${badgeCls(iv.overall_score)}`}>{scoreLabel(iv.overall_score)}</span>
                        : <span className="badge badge-neutral">{iv.status}</span>
                      }
                    </div>
                    <div style={{ flex: 1, fontSize: 12, color: 'var(--muted)', fontFamily: 'var(--font-mono)' }}>
                      {fmtMin(iv.duration_seconds)}
                    </div>
                    <div style={{ flex: 1, fontSize: 12, color: 'var(--muted)' }}>{iv.date}</div>
                  </button>

                  {/* Delete / confirm area */}
                  <div className="row gap-6 no-drag" style={{ padding: '0 14px 0 8px', flexShrink: 0 }}>
                    {confirmId === iv.session_id ? (
                      <>
                        <span style={{ fontSize: 12, color: 'var(--weak)', marginRight: 4 }}>Delete?</span>
                        <button
                          onClick={() => handleDelete(iv.session_id)}
                          disabled={deleting === iv.session_id}
                          style={{
                            fontSize: 11, padding: '4px 10px', borderRadius: 6, cursor: 'pointer',
                            background: 'var(--weak)', color: '#fff', border: 'none', fontWeight: 500,
                          }}
                        >
                          {deleting === iv.session_id ? '…' : 'Yes, delete'}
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
          )}

        </div>
      </div>
    </div>
  )
}
