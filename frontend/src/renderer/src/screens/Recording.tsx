import { useState, useEffect, useRef } from 'react'
import { useNavigate, useLocation } from 'react-router-dom'

export default function Recording() {
  const navigate = useNavigate()
  const location = useLocation()
  const sessionId: string = (location.state as { session_id?: string })?.session_id ?? ''
  const hasSystemAudio: boolean = (location.state as { has_system_audio?: boolean })?.has_system_audio ?? false

  const [elapsed, setElapsed] = useState(0)
  const [levels, setLevels] = useState<number[]>(Array(24).fill(0.2))
  const [stopping, setStopping] = useState(false)
  const [paused, setPaused] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const timerRef = useRef<ReturnType<typeof setInterval> | null>(null)
  const animRef = useRef<ReturnType<typeof setInterval> | null>(null)
  const pausedRef = useRef(false)

  useEffect(() => {
    timerRef.current = setInterval(() => {
      if (!pausedRef.current) setElapsed(s => s + 1)
    }, 1000)
    animRef.current = setInterval(() => {
      if (!pausedRef.current) setLevels(prev => prev.map(() => 0.1 + Math.random() * 0.9))
    }, 120)
    return () => {
      if (timerRef.current) clearInterval(timerRef.current)
      if (animRef.current) clearInterval(animRef.current)
    }
  }, [])

  function fmt(s: number) {
    return `${Math.floor(s / 60).toString().padStart(2, '0')}:${(s % 60).toString().padStart(2, '0')}`
  }

  async function handlePause() {
    const next = !paused
    pausedRef.current = next
    setPaused(next)
    if (next) {
      await window.api.recording.pause()
    } else {
      await window.api.recording.resume()
    }
  }

  async function handleStop() {
    setStopping(true)
    if (timerRef.current) clearInterval(timerRef.current)
    if (animRef.current) clearInterval(animRef.current)

    try {
      const result = await window.api.recording.stop()
      const sid = 'session_id' in result ? result.session_id : sessionId
      navigate(`/processing/${sid}`)
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Failed to stop recording')
      setStopping(false)
    }
  }

  return (
    <div style={{
      height: '100vh',
      display: 'flex',
      flexDirection: 'column',
      alignItems: 'center',
      justifyContent: 'center',
      gap: 32,
      background: 'var(--bg)',
      position: 'relative'
    }}>
      <div className="titlebar" style={{ position: 'absolute', top: 0, left: 0, right: 0 }} />

      {error && (
        <div style={{
          position: 'absolute', top: 60, left: '50%', transform: 'translateX(-50%)',
          background: 'var(--red-100)', border: '1px solid #FECACA', borderRadius: 8,
          padding: '10px 20px', fontSize: 13, color: 'var(--red-700)'
        }}>
          {error}
        </div>
      )}

      {/* Record / Paused indicator */}
      <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
        <div style={{
          width: 9, height: 9, borderRadius: paused ? 2 : '50%',
          background: paused ? 'var(--gray-400)' : 'var(--red-700)',
          animation: paused ? 'none' : 'blink 1.2s ease-in-out infinite',
          transition: 'border-radius 0.2s, background 0.2s'
        }} />
        <style>{`@keyframes blink { 0%,100%{opacity:1} 50%{opacity:0.3} }`}</style>
        <span className="t-label" style={{ color: paused ? 'var(--gray-400)' : 'var(--red-700)', letterSpacing: 2, transition: 'color 0.2s' }}>
          {paused ? 'PAUSED' : 'RECORDING'}
        </span>
      </div>

      {/* Timer */}
      <div style={{
        fontFamily: 'var(--font-mono)',
        fontSize: 80,
        fontWeight: 700,
        letterSpacing: -4,
        color: 'var(--text)',
        lineHeight: 1,
        fontVariantNumeric: 'tabular-nums'
      }}>
        {fmt(elapsed)}
      </div>

      {/* Waveform */}
      <div style={{ display: 'flex', alignItems: 'center', gap: 3, height: 48 }}>
        {levels.map((lvl, i) => (
          <div key={i} style={{
            width: 3,
            height: Math.max(6, lvl * 44),
            borderRadius: 2,
            background: 'var(--blue-400)',
            opacity: 0.6 + lvl * 0.4,
            transition: 'height 0.1s ease'
          }} />
        ))}
      </div>

      <p style={{ fontSize: 14, color: 'var(--text-2)', textAlign: 'center', maxWidth: 340, lineHeight: 1.7 }}>
        {hasSystemAudio ? (
          <>
            Capturing mic + system audio (interviewer).
            <br />
            Join your call now — recording continues in the background.
          </>
        ) : (
          <>
            Recording from microphone only.
            <br />
            Join your call now — recording continues in the background.
          </>
        )}
      </p>

      {hasSystemAudio && (
        <div style={{
          display: 'flex', alignItems: 'center', gap: 6,
          background: 'var(--green-100)', border: '1px solid #BBF7D0',
          borderRadius: 20, padding: '6px 12px', fontSize: 12, color: 'var(--green-700)'
        }}>
          <svg width="12" height="12" viewBox="0 0 12 12" fill="none">
            <circle cx="6" cy="6" r="5" fill="var(--green-700)" opacity="0.15" />
            <path d="M3.5 6l2 2 3-3" stroke="var(--green-700)" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
          System audio active
        </div>
      )}

      <div style={{ display: 'flex', gap: 12 }} className="no-drag">
        <button
          className="btn btn-lg"
          style={{
            background: paused ? 'var(--accent)' : 'var(--paper-2)',
            color: paused ? '#fff' : 'var(--ink)',
            border: '1px solid var(--line)',
            transition: 'background 0.2s, color 0.2s'
          }}
          onClick={handlePause}
          disabled={stopping}
        >
          {paused ? '▶ Resume' : '⏸ Pause'}
        </button>
        <button
          className="btn btn-lg no-drag"
          style={{ background: '#c0392b', color: '#fff', border: 'none' }}
          onClick={handleStop}
          disabled={stopping}
        >
          {stopping ? 'Stopping…' : 'Stop & Process'}
        </button>
      </div>
    </div>
  )
}
