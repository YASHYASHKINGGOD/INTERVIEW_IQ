import { useEffect, useMemo, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { useNavigate, useParams } from 'react-router-dom'
import TopNav from '../components/TopNav'

const SERVER_PORT = 37421

// ── Types ─────────────────────────────────────────────────────
type Turn = { speaker: string; text: string; timestamp: string }

type Question = {
  thread_id: number
  question_text: string
  question_type: string
  product_case_subtype: string | null
  score: number
  score_label: string
  what_was_good: string[]
  what_was_missing: string[]
  rewrite_suggestion: string
  resume_signals: Record<string, number> | null
  behavioural_signals: Record<string, number> | null
  transcript_turns: Turn[]
  talk_time_seconds: number
}

type Overall = {
  overall_score: number
  universal_scores: Record<string, number>
  top_strengths: string[]
  top_gaps: string[]
  improvement_priorities: string[]
  question_type_breakdown: Record<string, number | null>
  talk_time_ratio: { candidate: number; interviewer: number }
}

type Report = {
  session_id: string
  questions: Question[]
  overall: Overall
  _context?: { role?: string; company?: string; seniority?: string }
}

// ── Helpers ───────────────────────────────────────────────────
function scoreColor(s: number) {
  if (s >= 80) return 'var(--strong)'
  if (s >= 65) return 'var(--accent)'
  if (s >= 45) return 'var(--needs)'
  return 'var(--weak)'
}
function scoreBg(s: number) {
  if (s >= 80) return 'var(--strong-soft)'
  if (s >= 65) return 'var(--good-soft)'
  if (s >= 45) return 'var(--needs-soft)'
  return 'var(--weak-soft)'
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
function fmtType(t: string) {
  return t.replace(/_/g, ' ').replace(/\b\w/g, c => c.toUpperCase())
}
function fmtMin(sec: number) {
  return Math.round(sec / 60) + ' min'
}
function fmtDuration(sec: number) {
  const m = Math.floor(sec / 60)
  const s = Math.floor(sec % 60)
  return `${m}:${String(s).padStart(2, '0')}`
}
function tsToSeconds(ts: string): number {
  const parts = ts.split(':').map(Number)
  if (parts.length === 2) return parts[0] * 60 + parts[1]
  if (parts.length === 3) return parts[0] * 3600 + parts[1] * 60 + parts[2]
  return 0
}
function getQuestionRange(q: Question): [number, number] {
  const turns = q.transcript_turns ?? []
  const times = turns.map(t => tsToSeconds(t.timestamp)).filter(t => t > 0)
  if (!times.length) return [0, 0]
  return [Math.min(...times), Math.max(...times) + 60]
}
function questionAtTime(questions: Question[], time: number): Question | null {
  // Pick the question whose start is the latest one that is still <= current time.
  // Avoids false matches when ranges overlap between adjacent questions.
  let best: Question | null = null
  let bestStart = -1
  for (const q of questions) {
    const [s] = getQuestionRange(q)
    if (s > 0 && s <= time && s > bestStart) {
      best = q
      bestStart = s
    }
  }
  return best
}
// Convert 1-4 scale → 0-100
function signalPct(v: number) { return Math.round(((v - 1) / 3) * 100) }

// ── Score Dial ────────────────────────────────────────────────
function ScoreDial({ score, size = 96 }: { score: number; size?: number }) {
  const r = size / 2 - 4
  const c = 2 * Math.PI * r
  const dash = c * (score / 100)
  const color = scoreColor(score)
  return (
    <div style={{ width: size, height: size, position: 'relative', display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0 }}>
      <svg width={size} height={size} style={{ position: 'absolute', inset: 0, transform: 'rotate(-90deg)' }}>
        <circle cx={size/2} cy={size/2} r={r} fill="none" stroke="var(--line)" strokeWidth={4} />
        <circle cx={size/2} cy={size/2} r={r} fill="none" stroke={color} strokeWidth={4}
          strokeDasharray={`${dash} ${c}`} strokeLinecap="round" />
      </svg>
      <span style={{ fontFamily: 'var(--font-serif)', fontSize: size * 0.36, lineHeight: 1, color, position: 'relative' }}>
        {score}
      </span>
    </div>
  )
}

// ── Signal bars ───────────────────────────────────────────────
function SignalBars({ signals }: { signals: Record<string, number> }) {
  const labels: Record<string, string> = {
    clarity: 'Clarity', structure: 'Structure', specificity: 'Specificity',
    confidence: 'Confidence', conciseness: 'Conciseness',
  }
  return (
    <div>
      {Object.entries(signals).map(([k, v]) => {
        const pct = signalPct(v)
        const color = pct >= 70 ? 'var(--strong)' : pct >= 50 ? 'var(--accent)' : pct >= 35 ? 'var(--needs)' : 'var(--weak)'
        return (
          <div className="signal-row" key={k}>
            <span className="signal-label">{labels[k] ?? k}</span>
            <div className="signal-track"><div className="signal-fill" style={{ width: pct + '%', background: color }} /></div>
            <span className="signal-val">{pct}</span>
          </div>
        )
      })}
    </div>
  )
}

// ── Audio player ─────────────────────────────────────────────
function AudioPlayer({ sessionId, audioRef, onDurationChange, compact = false }: {
  sessionId: string
  audioRef: React.RefObject<HTMLAudioElement | null>
  onDurationChange?: (d: number) => void
  compact?: boolean
}) {
  const [playing, setPlaying] = useState(false)
  const [pos, setPos] = useState(0)
  const [duration, setDuration] = useState(0)
  const [rate, setRate] = useState(1)
  const src = `http://127.0.0.1:${SERVER_PORT}/api/audio/${sessionId}`

  useEffect(() => {
    const el = audioRef.current
    if (!el) return
    const onTime = () => setPos(el.currentTime)
    const onDur = () => { const d = el.duration || 0; setDuration(d); onDurationChange?.(d) }
    const onPlay = () => setPlaying(true)
    const onPause = () => setPlaying(false)
    el.addEventListener('timeupdate', onTime)
    el.addEventListener('loadedmetadata', onDur)
    el.addEventListener('durationchange', onDur)
    el.addEventListener('play', onPlay)
    el.addEventListener('pause', onPause)
    return () => {
      el.removeEventListener('timeupdate', onTime)
      el.removeEventListener('loadedmetadata', onDur)
      el.removeEventListener('durationchange', onDur)
      el.removeEventListener('play', onPlay)
      el.removeEventListener('pause', onPause)
    }
  }, [])

  function toggle() {
    const el = audioRef.current
    if (!el) return
    playing ? el.pause() : el.play()
  }

  function seek(e: React.MouseEvent<HTMLDivElement>) {
    const el = audioRef.current
    if (!el || !duration) return
    const rect = e.currentTarget.getBoundingClientRect()
    el.currentTime = ((e.clientX - rect.left) / rect.width) * duration
  }

  function cycleRate() {
    const el = audioRef.current
    const next = rate === 1 ? 1.5 : rate === 1.5 ? 2 : 1
    setRate(next)
    if (el) el.playbackRate = next
  }

  const pct = duration ? (pos / duration) * 100 : 0

  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 12, padding: compact ? '8px 12px' : '12px 16px', background: 'var(--paper-2)', borderRadius: 10, border: '1px solid var(--line)' }}>
      <audio ref={audioRef} src={src} preload="metadata" style={{ display: 'none' }} />
      <button
        className="no-drag"
        onClick={toggle}
        style={{ width: 34, height: 34, borderRadius: '50%', background: 'var(--accent)', color: '#fff', display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0, fontSize: 12 }}
      >
        {playing ? '❚❚' : '▶'}
      </button>
      <div
        className="no-drag"
        onClick={seek}
        style={{ flex: 1, height: 5, background: 'var(--line)', borderRadius: 3, position: 'relative', cursor: 'pointer' }}
      >
        <div style={{ position: 'absolute', left: 0, top: 0, bottom: 0, width: `${pct}%`, background: 'var(--accent)', borderRadius: 3 }} />
        <div style={{ position: 'absolute', left: `${pct}%`, top: '50%', transform: 'translate(-50%, -50%)', width: 11, height: 11, borderRadius: '50%', background: '#fff', border: '2px solid var(--accent)' }} />
      </div>
      <span className="mono" style={{ fontSize: 11, color: 'var(--muted)', minWidth: 80, textAlign: 'right' }}>
        {fmtDuration(pos)} / {fmtDuration(duration)}
      </span>
      <button
        className="no-drag"
        onClick={cycleRate}
        style={{ fontSize: 11, padding: '3px 8px', borderRadius: 4, background: 'var(--card)', border: '1px solid var(--line)', color: 'var(--muted)', fontFamily: 'var(--font-mono)', cursor: 'pointer' }}
      >
        {rate}×
      </button>
    </div>
  )
}

// ── Waveform ─────────────────────────────────────────────────
function Waveform({ questions, totalSec, onSelectQ, selectedId, onSeekTo }: {
  questions: Question[]
  totalSec: number
  onSelectQ: (id: number) => void
  selectedId: number | null
  onSeekTo: (seconds: number) => void
}) {
  const bars = useMemo(() => {
    const arr = []
    for (let i = 0; i < 120; i++) {
      arr.push(0.15 + 0.85 * Math.abs(Math.sin(i * 0.3) + 0.6 * Math.cos(i * 0.7)) / 1.6)
    }
    return arr
  }, [])

  return (
    <div style={{ position: 'relative' }}>
      <div className="waveform" style={{ cursor: 'pointer' }}>
        {bars.map((h, i) => {
          const t = (i / bars.length) * totalSec
          const inQ = questionAtTime(questions, t)
          const isActive = inQ && inQ.thread_id === selectedId
          return (
            <div
              key={i}
              style={{
                flex: 1, height: `${h * 100}%`, borderRadius: 1, minHeight: 2,
                background: isActive ? 'var(--accent)' : inQ ? 'var(--accent-soft)' : 'var(--line-2)',
                transition: 'background 0.1s',
              }}
              onClick={() => {
                onSeekTo(t)
                if (inQ) onSelectQ(inQ.thread_id)
              }}
            />
          )
        })}
      </div>
      <div className="wave-markers">
        {questions.map(q => {
          const [s] = getQuestionRange(q)
          const pct = totalSec > 0 ? (s / totalSec) * 100 : ((q.thread_id - 1) / questions.length) * 100
          return (
            <div key={q.thread_id} className="wave-marker" style={{ left: `${Math.min(pct, 98)}%` }}>
              <div className="wave-q-tick" />
              <span>Q{q.thread_id}</span>
            </div>
          )
        })}
      </div>
    </div>
  )
}

// ── Inline edit ───────────────────────────────────────────────
function InlineEdit({ value, placeholder, onSave }: { value: string; placeholder: string; onSave: (v: string) => void }) {
  const [editing, setEditing] = useState(false)
  const [draft, setDraft] = useState(value)
  useEffect(() => setDraft(value), [value])

  function commit() {
    setEditing(false)
    if (draft !== value) onSave(draft)
  }

  if (editing) return (
    <input autoFocus className="input no-drag" value={draft} placeholder={placeholder}
      onChange={e => setDraft(e.target.value)} onBlur={commit}
      onKeyDown={e => { if (e.key === 'Enter') commit(); if (e.key === 'Escape') { setDraft(value); setEditing(false) } }}
      style={{ height: 28, padding: '0 6px', fontSize: 'inherit', fontWeight: 'inherit', display: 'inline-block', width: 'auto', minWidth: 100 }}
    />
  )
  return (
    <span className="no-drag" onClick={() => setEditing(true)} title="Click to edit"
      style={{ cursor: 'text', borderBottom: '1px dashed var(--line-2)', paddingBottom: 1, color: value ? 'inherit' : 'var(--faint)' }}>
      {value || placeholder}
    </span>
  )
}

// ── Overview pane ─────────────────────────────────────────────
function OverviewPane({ report, onSelectQ }: { report: Report; onSelectQ: (id: number) => void }) {
  const o = report.overall
  const breakdown = Object.entries(o.question_type_breakdown ?? {}).filter(([, v]) => v !== null) as [string, number][]

  return (
    <div className="col gap-16" style={{ padding: '28px 32px' }}>
      {/* Score hero */}
      <div className="card" style={{ padding: 28 }}>
        <div className="row gap-24" style={{ alignItems: 'center' }}>
          <ScoreDial score={o.overall_score} size={100} />
          <div style={{ flex: 1 }}>
            <div className="eyebrow mb-6">Overall score</div>
            <div style={{ fontFamily: 'var(--font-serif)', fontSize: 28, lineHeight: 1.15, letterSpacing: '-0.02em' }}>
              {scoreLabel(o.overall_score)}. {o.overall_score >= 65 ? 'Solid performance.' : 'Room to grow.'}
            </div>
            <div className="row gap-16 mt-12" style={{ fontSize: 13, color: 'var(--muted)' }}>
              <span>{report.questions.length} questions</span>
              {o.talk_time_ratio?.candidate && (
                <span>You spoke {Math.round(o.talk_time_ratio.candidate * 100)}% of the time</span>
              )}
            </div>
          </div>
        </div>

        <hr className="hr mt-24 mb-24" />

        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 32 }}>
          <div>
            <div className="eyebrow mb-12">Universal signals</div>
            {o.universal_scores && <SignalBars signals={o.universal_scores} />}
          </div>
          {breakdown.length > 0 && (
            <div>
              <div className="eyebrow mb-12">By question type</div>
              {breakdown.map(([type, score]) => (
                <div key={type} className="row gap-12" style={{ padding: '7px 0', borderBottom: '1px solid var(--line)' }}>
                  <span style={{ fontSize: 13, flex: 1 }}>{fmtType(type)}</span>
                  <span style={{ fontSize: 12, color: score >= 65 ? 'var(--strong)' : score >= 45 ? 'var(--needs)' : 'var(--weak)', fontFamily: 'var(--font-mono)', fontWeight: 500 }}>
                    {score}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Strengths + Gaps */}
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
        <div className="card" style={{ padding: 22 }}>
          <div className="row gap-8 mb-14">
            <span style={{ color: 'var(--strong)' }}>✓</span>
            <span className="eyebrow">What went well</span>
          </div>
          <ul className="col gap-10" style={{ listStyle: 'none' }}>
            {o.top_strengths.map((s, i) => (
              <li key={i} style={{ fontSize: 13.5, lineHeight: 1.6, color: 'var(--ink-2)' }}>{s}</li>
            ))}
          </ul>
        </div>
        <div className="card" style={{ padding: 22 }}>
          <div className="row gap-8 mb-14">
            <span style={{ color: 'var(--weak)' }}>✕</span>
            <span className="eyebrow">What got in the way</span>
          </div>
          <ul className="col gap-10" style={{ listStyle: 'none' }}>
            {o.top_gaps.map((g, i) => (
              <li key={i} style={{ fontSize: 13.5, lineHeight: 1.6, color: 'var(--ink-2)' }}>{g}</li>
            ))}
          </ul>
        </div>
      </div>

      {/* Improvement priorities */}
      {o.improvement_priorities?.length > 0 && (
        <div className="card" style={{ padding: 28 }}>
          <div className="eyebrow mb-16">Before your next round</div>
          <div className="col gap-16">
            {o.improvement_priorities.map((p, i) => (
              <div key={i} className="row gap-16" style={{ alignItems: 'flex-start' }}>
                <span style={{ fontFamily: 'var(--font-serif)', fontSize: 28, lineHeight: 0.9, color: 'var(--accent)', minWidth: 28, textAlign: 'right' }}>
                  {String(i + 1).padStart(2, '0')}
                </span>
                <p style={{ fontSize: 13.5, lineHeight: 1.65, color: 'var(--ink-2)', flex: 1 }}>{p}</p>
              </div>
            ))}
          </div>
          <div className="mt-20" style={{ padding: '12px 16px', background: 'var(--paper-2)', borderRadius: 10 }}>
            <div className="row" style={{ justifyContent: 'space-between', alignItems: 'center', gap: 12 }}>
              <span style={{ fontSize: 13, color: 'var(--ink-2)' }}>Start with the highest-impact question from this session:</span>
              <button className="btn btn-accent btn-sm no-drag" onClick={() => {
                const lowest = [...report.questions].sort((a, b) => a.score - b.score)[0]
                if (lowest) onSelectQ(lowest.thread_id)
              }}>
                Open weakest Q →
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}

// ── Selection comment ─────────────────────────────────────────
const ANNOTATION_TYPES = [
  { id: 'note',     label: '📝 Note' },
  { id: 'question', label: '❓ Question' },
  { id: 'flag',     label: '🚩 Flag' },
]

function SelectionComment({ sessionId, threadId, children }: {
  sessionId: string
  threadId: number
  children: React.ReactNode
}) {
  const [anchor, setAnchor] = useState<{ x: number; y: number } | null>(null)
  const [selectedText, setSelectedText] = useState('')
  const [open, setOpen] = useState(false)
  const [comment, setComment] = useState('')
  const [type, setType] = useState('note')
  const [saving, setSaving] = useState(false)
  const [saved, setSaved] = useState(false)
  const popoverRef = useRef<HTMLDivElement>(null)

  function handleMouseUp() {
    // Small delay so selection is committed
    setTimeout(() => {
      const sel = window.getSelection()
      const text = sel?.toString().trim() ?? ''
      if (text.length < 2) { setAnchor(null); return }
      const range = sel!.getRangeAt(0)
      const rect = range.getBoundingClientRect()
      setSelectedText(text)
      setAnchor({ x: rect.left + rect.width / 2, y: rect.top - 8 })
      setOpen(false)
      setSaved(false)
    }, 10)
  }

  useEffect(() => {
    function onDown(e: MouseEvent) {
      if (popoverRef.current?.contains(e.target as Node)) return
      setAnchor(null)
      setOpen(false)
      setComment('')
    }
    document.addEventListener('mousedown', onDown)
    return () => document.removeEventListener('mousedown', onDown)
  }, [])

  async function submit() {
    if (!comment.trim()) return
    setSaving(true)
    await window.api.annotations.save(sessionId, {
      thread_id: threadId,
      selected_text: selectedText,
      comment: comment.trim(),
      annotation_type: type,
    })
    setSaving(false)
    setSaved(true)
    setComment('')
    setTimeout(() => { setAnchor(null); setOpen(false); setSaved(false) }, 800)
  }

  return (
    <div onMouseUp={handleMouseUp}>
      {children}

      {/* Floating CTA — portal so it's never clipped */}
      {anchor && !open && createPortal(
        <button
          ref={popoverRef as React.RefObject<HTMLButtonElement>}
          className="no-drag"
          onMouseDown={e => e.preventDefault()}
          onClick={() => setOpen(true)}
          style={{
            position: 'fixed',
            left: anchor.x,
            top: anchor.y - 8,
            transform: 'translate(-50%, -100%)',
            zIndex: 9999,
            display: 'flex', alignItems: 'center', gap: 5,
            padding: '6px 12px', borderRadius: 20,
            background: 'var(--ink)', color: 'var(--paper)',
            fontSize: 12, fontWeight: 500, cursor: 'pointer',
            border: 'none', boxShadow: '0 3px 12px rgba(0,0,0,0.22)',
            whiteSpace: 'nowrap', letterSpacing: '0.01em',
          }}
        >
          ✎ Comment
        </button>,
        document.body
      )}

      {/* Popover — also portal */}
      {anchor && open && createPortal(
        <div
          ref={popoverRef}
          style={{
            position: 'fixed',
            left: Math.min(anchor.x, window.innerWidth - 296),
            top: anchor.y - 8,
            transform: 'translateY(-100%)',
            zIndex: 9999,
            width: 280,
            background: 'var(--card)',
            border: '1px solid var(--line)',
            borderRadius: 12,
            boxShadow: '0 6px 24px rgba(0,0,0,0.14)',
            padding: 14,
          }}
        >
          <div style={{
            fontSize: 11.5, color: 'var(--muted)', marginBottom: 10,
            padding: '6px 10px', background: 'var(--paper-2)', borderRadius: 6,
            borderLeft: '2px solid var(--accent)',
            maxHeight: 52, overflow: 'hidden',
            display: '-webkit-box', WebkitLineClamp: 2, WebkitBoxOrient: 'vertical',
          }}>
            "{selectedText}"
          </div>

          <div className="row gap-5 mb-8">
            {ANNOTATION_TYPES.map(t => (
              <button
                key={t.id}
                onMouseDown={e => e.preventDefault()}
                onClick={() => setType(t.id)}
                style={{
                  fontSize: 10.5, padding: '3px 8px', borderRadius: 12, cursor: 'pointer',
                  background: type === t.id ? 'var(--accent)' : 'var(--paper-2)',
                  color: type === t.id ? '#fff' : 'var(--muted)',
                  border: type === t.id ? '1px solid var(--accent)' : '1px solid var(--line)',
                }}
              >
                {t.label}
              </button>
            ))}
          </div>

          <textarea
            autoFocus
            className="input"
            placeholder="Add your note…"
            value={comment}
            onChange={e => setComment(e.target.value)}
            onKeyDown={e => { if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) submit() }}
            rows={2}
            style={{ width: '100%', fontSize: 12.5, resize: 'none', padding: '7px 10px', lineHeight: 1.5, marginBottom: 8 }}
          />

          <div className="row gap-6" style={{ justifyContent: 'flex-end' }}>
            <button
              onMouseDown={e => e.preventDefault()}
              onClick={() => { setAnchor(null); setOpen(false) }}
              style={{ fontSize: 11, padding: '4px 8px', borderRadius: 6, cursor: 'pointer', background: 'transparent', border: '1px solid var(--line)', color: 'var(--muted)' }}
            >Cancel</button>
            <button
              onMouseDown={e => e.preventDefault()}
              onClick={submit}
              disabled={saving || !comment.trim()}
              style={{ fontSize: 11, padding: '4px 10px', borderRadius: 6, cursor: 'pointer', background: saved ? 'var(--strong)' : 'var(--accent)', color: '#fff', border: 'none', fontWeight: 500 }}
            >
              {saved ? '✓ Saved' : saving ? '…' : 'Save ⌘↵'}
            </button>
          </div>
        </div>,
        document.body
      )}
    </div>
  )
}

// ── Question pane ─────────────────────────────────────────────
function QuestionPane({ q, audioRef, sessionId, existingFeedback }: {
  q: Question
  audioRef: React.RefObject<HTMLAudioElement | null>
  sessionId: string
  existingFeedback: { rating: string; tags: string[]; comment: string } | null
}) {
  function seek(ts: string) {
    const el = audioRef.current
    if (!el) return
    el.currentTime = tsToSeconds(ts)
    // Only play if already playing; otherwise just move the playhead
    if (!el.paused) el.play()
  }

  const signals = q.resume_signals ?? q.behavioural_signals
  const signalLabels: Record<string, string> = {
    quantification: 'Quantification', ownership_language: 'Ownership', depth: 'Depth', relevance: 'Relevance',
    authenticity: 'Authenticity', company_research: 'Research', self_awareness: 'Self-awareness',
    narrative: 'Narrative', conciseness: 'Conciseness',
  }

  return (
    <div style={{ display: 'grid', gridTemplateColumns: 'minmax(300px, 0.9fr) 1fr', gap: 16, alignItems: 'start', padding: '20px 24px 28px' }}>

      {/* LEFT — sticky transcript */}
      <div className="card" style={{ padding: 0, overflow: 'hidden', position: 'sticky', top: 16, alignSelf: 'start' }}>
        <div className="row" style={{
          padding: '12px 18px', borderBottom: '1px solid var(--line)',
          justifyContent: 'space-between', alignItems: 'center',
          background: 'var(--paper-2)',
        }}>
          <div className="col gap-2">
            <span className="eyebrow">Q{q.thread_id} · Transcript</span>
            {q.talk_time_seconds > 0 && (
              <span className="mono text-faint" style={{ fontSize: 10.5 }}>
                {fmtMin(q.talk_time_seconds)} answer
              </span>
            )}
          </div>
          <span className={`badge ${badgeCls(q.score)}`}>{scoreLabel(q.score)} · {q.score}</span>
        </div>
        <div className="selectable" style={{ padding: '16px 20px 20px', maxHeight: '65vh', overflowY: 'auto' }}>
          <div className="col gap-14">
            {q.transcript_turns.map((t, i) => (
              <div key={i} className="col gap-4">
                <div className="row gap-8" style={{ justifyContent: 'space-between' }}>
                  <div className="mono" style={{
                    fontSize: 10, letterSpacing: '0.1em', textTransform: 'uppercase',
                    color: t.speaker === 'candidate' ? 'var(--accent)' : 'var(--faint)', fontWeight: 500,
                  }}>
                    {t.speaker === 'candidate' ? 'You' : 'Interviewer'}
                  </div>
                  {t.timestamp && (
                    <button
                      className="no-drag"
                      onClick={() => seek(t.timestamp)}
                      style={{ fontSize: 10, color: 'var(--faint)', fontFamily: 'var(--font-mono)', cursor: 'pointer', padding: '1px 4px', borderRadius: 3, border: '1px solid var(--line)' }}
                    >
                      {t.timestamp}
                    </button>
                  )}
                </div>
                <p style={{
                  fontSize: 13.5, lineHeight: 1.65,
                  color: t.speaker === 'candidate' ? 'var(--ink)' : 'var(--muted)',
                  fontStyle: t.speaker === 'candidate' ? 'normal' : 'italic',
                }}>
                  {t.text}
                </p>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* RIGHT — feedback (wrapped for text selection annotations) */}
      <SelectionComment sessionId={sessionId} threadId={q.thread_id}>
      <div className="col gap-14">
        {/* Question text + score */}
        <div style={{ padding: '16px 20px', background: 'var(--card)', borderRadius: 12, border: '1px solid var(--line)' }}>
          <div className="row" style={{ justifyContent: 'space-between', alignItems: 'flex-start', gap: 12 }}>
            <p style={{ fontSize: 15.5, fontWeight: 500, lineHeight: 1.45, color: 'var(--ink)', flex: 1 }}>
              {q.question_text}
            </p>
            <span style={{ fontFamily: 'var(--font-serif)', fontSize: 44, lineHeight: 1, color: scoreColor(q.score), flexShrink: 0, marginTop: -4 }}>
              {q.score}
            </span>
          </div>
          <div className="row gap-6 mt-10">
            <span className="badge badge-neutral">{fmtType(q.question_type)}</span>
            {q.product_case_subtype && <span className="badge badge-accent">{fmtType(q.product_case_subtype)}</span>}
          </div>
        </div>

        {/* What landed */}
        {q.what_was_good.length > 0 && (
          <div className="selectable" style={{ padding: 20, background: 'var(--strong-soft)', borderLeft: '3px solid var(--strong)', borderRadius: '0 10px 10px 0' }}>
            <div className="row gap-8 mb-12">
              <span style={{ width: 20, height: 20, borderRadius: 4, background: 'rgba(31,143,92,0.15)', color: 'var(--strong)', display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 12, fontWeight: 600 }}>✓</span>
              <span className="eyebrow" style={{ color: 'var(--strong)' }}>What landed</span>
            </div>
            <ul className="col gap-10" style={{ listStyle: 'none' }}>
              {q.what_was_good.map((item, i) => (
                <li key={i} style={{ fontSize: 13.5, lineHeight: 1.6, color: 'var(--ink-2)' }}>{item}</li>
              ))}
            </ul>
          </div>
        )}

        {/* What got in the way */}
        {q.what_was_missing.length > 0 && (
          <div className="selectable" style={{ padding: 20, background: 'var(--weak-soft)', borderLeft: '3px solid var(--weak)', borderRadius: '0 10px 10px 0' }}>
            <div className="row gap-8 mb-12">
              <span style={{ width: 20, height: 20, borderRadius: 4, background: 'rgba(193,74,60,0.12)', color: 'var(--weak)', display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 12, fontWeight: 600 }}>✕</span>
              <span className="eyebrow" style={{ color: 'var(--weak)' }}>What got in the way</span>
            </div>
            <ul className="col gap-10" style={{ listStyle: 'none' }}>
              {q.what_was_missing.map((item, i) => (
                <li key={i} style={{ fontSize: 13.5, lineHeight: 1.6, color: 'var(--ink-2)' }}>{item}</li>
              ))}
            </ul>
          </div>
        )}

        {/* Sub-scores */}
        {signals && Object.keys(signals).length > 0 && (
          <div className="card" style={{ padding: 20 }}>
            <div className="eyebrow mb-12">Sub-scores</div>
            {Object.entries(signals).map(([k, v]) => {
              const pct = signalPct(v)
              const color = pct >= 65 ? 'var(--strong)' : pct >= 45 ? 'var(--accent)' : pct >= 30 ? 'var(--needs)' : 'var(--weak)'
              return (
                <div className="signal-row" key={k}>
                  <span className="signal-label">{signalLabels[k] ?? k}</span>
                  <div className="signal-track"><div className="signal-fill" style={{ width: pct + '%', background: color }} /></div>
                  <span className="signal-val">{pct}</span>
                </div>
              )
            })}
          </div>
        )}

        {/* Feedback widget */}
        <FeedbackWidget sessionId={sessionId} threadId={q.thread_id} existing={existingFeedback} />
      </div>
      </SelectionComment>
    </div>
  )
}

// ── Feedback widget ───────────────────────────────────────────
const TAGS = [
  { id: 'wrong_score',      label: 'Wrong score' },
  { id: 'missing_context',  label: 'Missing context' },
  { id: 'good_structure',   label: 'Good structure' },
  { id: 'too_generic',      label: 'Too generic' },
  { id: 'inaccurate',       label: 'Inaccurate' },
  { id: 'very_helpful',     label: 'Very helpful' },
]

function FeedbackWidget({ sessionId, threadId, existing }: {
  sessionId: string
  threadId: number
  existing: { rating: string; tags: string[]; comment: string } | null
}) {
  const [rating, setRating] = useState<'good' | 'bad' | 'mixed' | null>(
    existing?.rating as 'good' | 'bad' | 'mixed' | null ?? null
  )
  const [tags, setTags] = useState<string[]>(existing?.tags ?? [])
  const [comment, setComment] = useState(existing?.comment ?? '')
  const [saved, setSaved] = useState(!!existing)
  const [open, setOpen] = useState(false)

  useEffect(() => {
    setRating(existing?.rating as 'good' | 'bad' | 'mixed' | null ?? null)
    setTags(existing?.tags ?? [])
    setComment(existing?.comment ?? '')
    setSaved(!!existing)
    setOpen(false)
  }, [threadId])

  function toggleTag(id: string) {
    setTags(prev => prev.includes(id) ? prev.filter(t => t !== id) : [...prev, id])
    setSaved(false)
  }

  async function submit() {
    if (!rating) return
    await window.api.feedback.save(sessionId, { thread_id: threadId, rating, tags, comment })
    setSaved(true)
    setOpen(false)
  }

  return (
    <div style={{ padding: '14px 20px', background: 'var(--paper-2)', borderRadius: 12, border: '1px solid var(--line)' }}>
      <div className="row gap-10" style={{ alignItems: 'center', justifyContent: 'space-between' }}>
        <span className="eyebrow" style={{ fontSize: 10 }}>Was this feedback useful?</span>
        <div className="row gap-6 no-drag">
          {(['good', 'mixed', 'bad'] as const).map(r => (
            <button
              key={r}
              onClick={() => { setRating(r); setSaved(false); setOpen(true) }}
              style={{
                width: 28, height: 28, borderRadius: 6, fontSize: 14, display: 'flex', alignItems: 'center', justifyContent: 'center',
                background: rating === r ? (r === 'good' ? 'var(--strong-soft)' : r === 'bad' ? 'var(--weak-soft)' : 'var(--paper)') : 'var(--card)',
                border: rating === r ? `1.5px solid ${r === 'good' ? 'var(--strong)' : r === 'bad' ? 'var(--weak)' : 'var(--accent)'}` : '1px solid var(--line)',
                cursor: 'pointer',
              }}
            >
              {r === 'good' ? '👍' : r === 'bad' ? '👎' : '〜'}
            </button>
          ))}
          {saved && <span style={{ fontSize: 11, color: 'var(--strong)' }}>Saved</span>}
        </div>
      </div>

      {open && (
        <div className="col gap-10" style={{ marginTop: 12 }}>
          <div className="row gap-6" style={{ flexWrap: 'wrap' }}>
            {TAGS.map(t => (
              <button
                key={t.id}
                onClick={() => toggleTag(t.id)}
                className="no-drag"
                style={{
                  fontSize: 11, padding: '4px 9px', borderRadius: 20, cursor: 'pointer',
                  background: tags.includes(t.id) ? 'var(--accent)' : 'var(--card)',
                  color: tags.includes(t.id) ? '#fff' : 'var(--ink-2)',
                  border: tags.includes(t.id) ? '1px solid var(--accent)' : '1px solid var(--line)',
                }}
              >
                {t.label}
              </button>
            ))}
          </div>
          <textarea
            className="input no-drag"
            placeholder="Optional: what was off, what was great…"
            value={comment}
            onChange={e => { setComment(e.target.value); setSaved(false) }}
            rows={2}
            style={{ fontSize: 12.5, resize: 'vertical', padding: '8px 12px', lineHeight: 1.5 }}
          />
          <div className="row gap-8" style={{ justifyContent: 'flex-end' }}>
            <button className="btn btn-sm no-drag" style={{ fontSize: 12 }} onClick={() => setOpen(false)}>Cancel</button>
            <button className="btn btn-accent btn-sm no-drag" style={{ fontSize: 12 }} onClick={submit} disabled={!rating}>Save feedback</button>
          </div>
        </div>
      )}
    </div>
  )
}

// ── Main ──────────────────────────────────────────────────────
export default function Report() {
  const navigate = useNavigate()
  const { sessionId } = useParams<{ sessionId: string }>()
  const [report, setReport] = useState<Report | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [role, setRole] = useState('')
  const [company, setCompany] = useState('')
  const [selectedId, setSelectedId] = useState<number | null>(null)
  const [feedbackMap, setFeedbackMap] = useState<Record<number, { rating: string; tags: string[]; comment: string }>>({})
  const [audioDuration, setAudioDuration] = useState(0)
  const audioRef = useRef<HTMLAudioElement | null>(null)

  useEffect(() => {
    if (!sessionId) { navigate('/'); return }
    Promise.all([
      window.api.report.get(sessionId),
      window.api.feedback.get(sessionId).catch(() => ({ feedback: [] })),
    ]).then(([data, fb]) => {
      const r = data as Report
      setReport(r)
      setRole(r._context?.role ?? '')
      setCompany(r._context?.company ?? '')
      const map: Record<number, { rating: string; tags: string[]; comment: string }> = {}
      for (const entry of (fb.feedback ?? [])) {
        if (entry.thread_id != null) map[entry.thread_id] = entry
      }
      setFeedbackMap(map)
    })
      .catch(e => setError((e as Error).message ?? 'Failed to load report'))
      .finally(() => setLoading(false))
  }, [sessionId])

  // As audio plays, auto-select the question at current time (only when not paused)
  useEffect(() => {
    if (!report) return
    const el = audioRef.current
    if (!el) return
    const onTime = () => {
      if (el.paused) return
      const q = questionAtTime(report.questions, el.currentTime)
      if (q) setSelectedId(prev => prev === q.thread_id ? prev : q.thread_id)
    }
    el.addEventListener('timeupdate', onTime)
    return () => el.removeEventListener('timeupdate', onTime)
  }, [report])

  function seekTo(seconds: number) {
    const el = audioRef.current
    if (!el) return
    el.currentTime = seconds
  }

  function seekAndPlay(seconds: number) {
    const el = audioRef.current
    if (!el) return
    el.currentTime = seconds
    el.play()
  }

  async function saveField(field: 'role' | 'company', value: string) {
    if (!sessionId) return
    if (field === 'role') setRole(value)
    if (field === 'company') setCompany(value)
    await window.api.sessions.updateContext(sessionId, { [field]: value })
  }

  if (loading) return (
    <div className="app-shell"><div className="titlebar" /><TopNav />
      <div className="page-content" style={{ display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
        <p style={{ color: 'var(--muted)' }}>Loading report…</p>
      </div>
    </div>
  )

  if (error || !report) return (
    <div className="app-shell"><div className="titlebar" /><TopNav />
      <div className="page-content"><div className="page-inner">
        <button className="btn btn-plain no-drag mb-16" onClick={() => navigate('/')}>← Back</button>
        <div style={{ background: 'var(--weak-soft)', borderLeft: '3px solid var(--weak)', borderRadius: '0 10px 10px 0', padding: 20 }}>
          <p style={{ color: 'var(--weak)' }}>{error ?? 'Report not found'}</p>
        </div>
      </div></div>
    </div>
  )

  const selectedQ = selectedId !== null ? report.questions.find(q => q.thread_id === selectedId) ?? null : null

  // Use real audio duration if loaded; otherwise fall back to last transcript timestamp + small buffer
  const transcriptEnd = report.questions.reduce((m, q) => {
    const times = (q.transcript_turns ?? []).map(t => tsToSeconds(t.timestamp)).filter(t => t > 0)
    return times.length ? Math.max(m, Math.max(...times)) : m
  }, 0)
  const totalSec = audioDuration > 0 ? audioDuration : transcriptEnd > 0 ? transcriptEnd + 30 : 1800

  return (
    <div className="app-shell">
      <div className="titlebar" />
      <TopNav />

      <div className="page-content">
        <div style={{ padding: '28px 32px 80px', maxWidth: 1400, margin: '0 auto' }}>

          {/* Back */}
          <button className="btn btn-plain no-drag mb-12" onClick={() => navigate('/')} style={{ marginLeft: -8 }}>
            ← Back to home
          </button>

          {/* Header row: title left | waveform + audio stacked top-right */}
          <div className="row" style={{ alignItems: 'flex-start', gap: 28, justifyContent: 'space-between', flexWrap: 'wrap', marginBottom: 20 }}>

            {/* Left: title + meta */}
            <div style={{ minWidth: 0, flex: '1 1 auto' }}>
              <div className="eyebrow mb-8">
                Report · {report.questions.length} questions · {sessionId?.slice(0, 8)}
              </div>
              <h1 style={{ fontFamily: 'var(--font-serif)', fontWeight: 300, fontSize: 34, lineHeight: 1.1, letterSpacing: '-0.02em' }}>
                <span style={{ fontStyle: 'italic' }}>
                  <InlineEdit value={role} placeholder="Add role" onSave={v => saveField('role', v)} />
                </span>
                {company && <> at <InlineEdit value={company} placeholder="Add company" onSave={v => saveField('company', v)} /></>}
              </h1>
              <div className="row gap-12 mt-12" style={{ fontSize: 13, color: 'var(--muted)', flexWrap: 'wrap' }}>
                <span className={`badge ${badgeCls(report.overall.overall_score)}`}>
                  {scoreLabel(report.overall.overall_score)} · {report.overall.overall_score}
                </span>
                <span>{report.questions.length} questions detected</span>
                {report.overall.talk_time_ratio?.candidate && (
                  <><span>·</span><span>You spoke {Math.round(report.overall.talk_time_ratio.candidate * 100)}% of the time</span></>
                )}
              </div>
            </div>

            {/* Right: waveform on top, audio player below */}
            <div style={{ flexShrink: 0, width: 420, display: 'flex', flexDirection: 'column', gap: 8 }}>
              <div style={{ padding: '10px 16px', background: 'var(--card)', borderRadius: 12, border: '1px solid var(--line)' }}>
                <div className="row mb-6" style={{ justifyContent: 'space-between' }}>
                  <span className="eyebrow" style={{ fontSize: 9 }}>Interview timeline</span>
                  <div className="row gap-10 mono" style={{ fontSize: 9.5, color: 'var(--faint)' }}>
                    <span className="row gap-4"><span style={{ width: 6, height: 6, background: 'var(--accent-soft)', borderRadius: 1, display: 'inline-block' }} /> question</span>
                    <span className="row gap-4"><span style={{ width: 6, height: 6, background: 'var(--accent)', borderRadius: 1, display: 'inline-block' }} /> selected</span>
                  </div>
                </div>
                <Waveform questions={report.questions} totalSec={totalSec} onSelectQ={setSelectedId} selectedId={selectedId} onSeekTo={seekAndPlay} />
              </div>
              <AudioPlayer sessionId={sessionId!} audioRef={audioRef} onDurationChange={setAudioDuration} />
            </div>
          </div>

          {/* Main grid */}
          <div style={{ display: 'grid', gridTemplateColumns: '300px 1fr', gap: 20 }}>

            {/* Left rail */}
            <div>
              <div className="row mb-10" style={{ alignItems: 'baseline', justifyContent: 'space-between', paddingLeft: 4 }}>
                <span className="eyebrow">{report.questions.length} questions</span>
                <button
                  onClick={() => setSelectedId(null)}
                  className="btn-plain no-drag"
                  style={{
                    fontSize: 11.5, padding: '3px 8px', cursor: 'pointer',
                    color: !selectedQ ? 'var(--ink)' : 'var(--faint)',
                    textDecoration: !selectedQ ? 'underline' : 'none',
                    textUnderlineOffset: 3,
                  }}
                >
                  Summary
                </button>
              </div>

              <div className="col gap-4">
                {report.questions.map(q => {
                  const active = selectedQ?.thread_id === q.thread_id
                  return (
                    <button
                      key={q.thread_id}
                      className="no-drag"
                      onClick={() => {
                        setSelectedId(q.thread_id)
                        const [start] = getQuestionRange(q)
                        if (start > 0) seekTo(start)
                      }}
                      style={{
                        width: '100%', padding: '11px 13px', textAlign: 'left',
                        borderRadius: 10,
                        background: active ? 'var(--card)' : 'transparent',
                        border: active ? '1px solid var(--line-2)' : '1px solid transparent',
                        display: 'flex', gap: 10, alignItems: 'flex-start',
                        cursor: 'pointer', transition: 'background 0.1s',
                      }}
                      onMouseEnter={e => { if (!active) e.currentTarget.style.background = 'var(--paper-2)' }}
                      onMouseLeave={e => { if (!active) e.currentTarget.style.background = 'transparent' }}
                    >
                      <span className="mono" style={{ fontSize: 10.5, color: 'var(--faint)', minWidth: 20, paddingTop: 2 }}>
                        Q{q.thread_id}
                      </span>
                      <div style={{ flex: 1, minWidth: 0 }}>
                        <div style={{ fontSize: 13, lineHeight: 1.35, color: 'var(--ink)' }}>
                          {q.question_text}
                        </div>
                        <div className="row gap-5 mt-6">
                          <span className="badge badge-neutral" style={{ fontSize: 10.5 }}>{fmtType(q.question_type)}</span>
                          <span className={`badge ${badgeCls(q.score)}`} style={{ fontSize: 10.5 }}>{scoreLabel(q.score)}</span>
                        </div>
                      </div>
                    </button>
                  )
                })}
              </div>
            </div>

            {/* Right pane */}
            <div style={{ background: 'var(--paper)', borderRadius: 14, border: '1px solid var(--line)', overflow: 'hidden' }}>
              {selectedQ
                ? <QuestionPane q={selectedQ} audioRef={audioRef} sessionId={sessionId!} existingFeedback={feedbackMap[selectedQ.thread_id] ?? null} />
                : <OverviewPane report={report} onSelectQ={setSelectedId} />
              }
            </div>
          </div>

        </div>
      </div>
    </div>
  )
}
