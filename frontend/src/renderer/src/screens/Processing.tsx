import { useEffect, useState, useRef } from 'react'
import { useNavigate, useParams, useLocation } from 'react-router-dom'

const STAGE_LABELS: Record<string, { label: string; detail: string }> = {
  queued:       { label: 'Queued',               detail: 'Waiting to start…' },
  uploading:    { label: 'Uploading audio',       detail: 'Sending to AssemblyAI…' },
  transcribing: { label: 'Transcribing',          detail: 'Speaker diarization running…' },
  segmenting:   { label: 'Segmenting questions',  detail: 'Identifying Q&A threads…' },
  analysing:    { label: 'Analysing answers',     detail: 'Running specialist agents in parallel…' },
  done:         { label: 'Report ready',          detail: '' },
  error:        { label: 'Error',                 detail: '' },
}

const STAGE_ORDER_FULL = ['queued', 'uploading', 'transcribing', 'segmenting', 'analysing']
const STAGE_ORDER_TEXT = ['queued', 'segmenting', 'analysing']

export default function Processing() {
  const navigate = useNavigate()
  const { sessionId } = useParams<{ sessionId: string }>()
  const location = useLocation()
  const transcriptFilename: string | undefined =
    (location.state as { transcript_filename?: string } | null)?.transcript_filename

  const [stage, setStage] = useState('queued')
  const [progress, setProgress] = useState(0)
  const [error, setError] = useState<string | null>(null)
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null)
  const mountedRef = useRef(true)

  function beginPolling() {
    if (!sessionId) return
    pollRef.current = setInterval(async () => {
      try {
        const status = await window.api.process.status(sessionId)
        setStage(status.stage)
        setProgress(status.progress)

        if (!mountedRef.current) return
        if (status.error) {
          setError(status.error)
          clearInterval(pollRef.current!)
          return
        }
        if (status.stage === 'done') {
          clearInterval(pollRef.current!)
          setTimeout(() => { if (mountedRef.current) navigate(`/report/${sessionId}`) }, 600)
        }
      } catch {
        // network blip — keep polling
      }
    }, 1500)
  }

  async function startProcessing() {
    if (!sessionId) return
    setError(null)

    let result
    if (transcriptFilename) {
      // Text transcript flow — bypass AssemblyAI
      result = await window.api.process.fromTranscript(sessionId, {
        transcript_filename: transcriptFilename,
        candidate_speaker: 'A',
      })
    } else {
      // Real recording flow — full AssemblyAI pipeline
      result = await window.api.process.start(sessionId, {})
    }

    if ('detail' in result) {
      if (mountedRef.current) setError(result.detail as string)
      return
    }
    if (mountedRef.current) beginPolling()
  }

  useEffect(() => {
    mountedRef.current = true
    if (!sessionId) { navigate('/'); return }

    window.api.process.status(sessionId).then(status => {
      if (!mountedRef.current) return
      if (status.stage === 'done') {
        navigate(`/report/${sessionId}`)
        return
      }
      if (status.stage === 'not_started' || status.stage === 'queued') {
        startProcessing()
      } else {
        setStage(status.stage)
        setProgress(status.progress)
        beginPolling()
      }
    })

    return () => {
      mountedRef.current = false
      if (pollRef.current) clearInterval(pollRef.current)
    }
  }, [sessionId])

  const isTextFlow = Boolean(transcriptFilename)
  const STAGE_ORDER = isTextFlow ? STAGE_ORDER_TEXT : STAGE_ORDER_FULL
  const currentIdx = STAGE_ORDER.indexOf(stage)
  const displayStages = isTextFlow
    ? ['segmenting', 'analysing']
    : ['uploading', 'transcribing', 'segmenting', 'analysing']

  return (
    <div style={{
      height: '100vh', display: 'flex', flexDirection: 'column',
      alignItems: 'center', justifyContent: 'center',
      background: 'var(--bg)', position: 'relative'
    }}>
      <div className="titlebar" style={{ position: 'absolute', top: 0, left: 0, right: 0 }} />

      {/* Back button — only shown on error so user can escape */}
      <button
        className="btn btn-ghost btn-sm no-drag"
        style={{ position: 'absolute', top: 44, left: 20 }}
        onClick={() => navigate('/')}
      >
        ← Home
      </button>

      <div style={{ width: 380 }}>
        <h1 className="t-page mb-8">Analysing your interview</h1>
        <p className="t-muted mb-24" style={{ fontSize: 14 }}>
          Running the full agent pipeline. This takes 2–4 minutes.
        </p>

        {/* Progress bar */}
        <div className="progress-track" style={{ marginBottom: 24, height: 4 }}>
          <div className="progress-fill" style={{ width: `${progress}%`, transition: 'width 0.6s ease' }} />
        </div>

        {error && (
          <div style={{
            background: 'var(--red-100)', border: '1px solid #FECACA',
            borderRadius: 8, padding: '12px 16px', marginBottom: 16,
            fontSize: 13, color: 'var(--red-700)'
          }}>
            {error}
            <br />
            <button
              className="btn btn-sm no-drag"
              style={{ marginTop: 8, color: 'var(--red-700)', background: 'transparent', padding: 0 }}
              onClick={() => { setError(null); startProcessing() }}
            >
              Retry
            </button>
          </div>
        )}

        {/* Stage list */}
        <div className="flex-col gap-4">
          {displayStages.map((s, i) => {
            const isDone = STAGE_ORDER.indexOf(s) < currentIdx
            const isActive = s === stage
            const isPending = !isDone && !isActive
            const info = STAGE_LABELS[s]
            return (
              <div key={s} style={{
                display: 'flex', alignItems: 'center', gap: 12, padding: '10px 12px',
                borderRadius: 8, background: isActive ? 'var(--blue-50)' : 'transparent',
                transition: 'background 0.3s'
              }}>
                <div style={{ width: 18, height: 18, display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0 }}>
                  {isDone && (
                    <svg width="16" height="16" viewBox="0 0 16 16" fill="none">
                      <circle cx="8" cy="8" r="7" fill="var(--green-100)" />
                      <path d="M5 8l2.5 2.5L11 5.5" stroke="var(--green-700)" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
                    </svg>
                  )}
                  {isActive && (
                    <>
                      <div style={{ width: 8, height: 8, borderRadius: '50%', background: 'var(--blue-600)', animation: 'pulse-dot 1s ease-in-out infinite' }} />
                      <style>{`@keyframes pulse-dot{0%,100%{opacity:1;transform:scale(1)}50%{opacity:0.5;transform:scale(0.85)}}`}</style>
                    </>
                  )}
                  {isPending && <div style={{ width: 8, height: 8, borderRadius: '50%', background: 'var(--gray-200)' }} />}
                </div>
                <div>
                  <div style={{
                    fontSize: 14, fontWeight: isActive ? 600 : 400,
                    color: isDone ? 'var(--gray-500)' : isActive ? 'var(--text)' : 'var(--gray-200)'
                  }}>
                    {info.label}
                  </div>
                  {isActive && info.detail && (
                    <div style={{ fontSize: 12, color: 'var(--gray-500)', marginTop: 1 }}>{info.detail}</div>
                  )}
                </div>
              </div>
            )
          })}
        </div>
      </div>
    </div>
  )
}
