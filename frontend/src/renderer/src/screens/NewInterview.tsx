import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import TopNav from '../components/TopNav'

export default function NewInterview() {
  const navigate = useNavigate()
  const [form, setForm] = useState({
    role: '',
    company: '',
    seniority: '',
    jd_text: '',
  })
  const [profileResume, setProfileResume] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let cancelled = false
    function load(attempt = 0) {
      window.api.profile.get()
        .then(p => { if (!cancelled) setProfileResume(p.resume_text ?? '') })
        .catch(() => { if (!cancelled && attempt < 8) setTimeout(() => load(attempt + 1), 500) })
    }
    load()
    return () => { cancelled = true }
  }, [])

  function set(key: string) {
    return (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) =>
      setForm(f => ({ ...f, [key]: e.target.value }))
  }

  async function handleStart() {
    setLoading(true)
    setError(null)
    try {
      const result = await window.api.recording.start({
        session_name: [form.role, form.company].filter(Boolean).join('-') || 'interview',
        role: form.role,
        company: form.company,
        seniority: form.seniority,
        jd_text: form.jd_text,
        // resume comes from profile automatically on the backend
      })

      if ('detail' in result) {
        setError(result.detail)
        return
      }
      navigate('/recording', {
        state: {
          session_id: result.session_id,
          context: form,
          has_system_audio: (result as { has_system_audio?: boolean }).has_system_audio ?? false,
        }
      })
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Failed to start recording')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="app-shell">
      <div className="titlebar" />
      <TopNav />

      <div className="page-content">
        <div className="page-inner" style={{ maxWidth: 560 }}>

          <button className="btn btn-plain no-drag mb-24" style={{ marginLeft: -8 }} onClick={() => navigate('/')}>
            ← Back
          </button>

          <div className="eyebrow mb-8">New interview</div>
          <h1 className="display" style={{ fontSize: 34, marginBottom: 32 }}>
            Set up your session.
          </h1>

          {error && (
            <div style={{
              background: 'var(--weak-soft)', border: '1px solid var(--weak)',
              borderRadius: 10, padding: '10px 16px', marginBottom: 20,
              fontSize: 13, color: 'var(--weak)'
            }}>
              {error}
            </div>
          )}

          <div className="col gap-14">

            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
              <div className="field">
                <label className="eyebrow mb-6" style={{ display: 'block', fontSize: 10 }}>Role</label>
                <input className="input no-drag" placeholder="e.g. Senior PM" value={form.role} onChange={set('role')} />
              </div>
              <div className="field">
                <label className="eyebrow mb-6" style={{ display: 'block', fontSize: 10 }}>Company</label>
                <input className="input no-drag" placeholder="e.g. Stripe" value={form.company} onChange={set('company')} />
              </div>
            </div>

            <div className="field">
              <label className="eyebrow mb-6" style={{ display: 'block', fontSize: 10 }}>Seniority</label>
              <select className="input no-drag" value={form.seniority} onChange={set('seniority')}>
                <option value="">Select level (optional)</option>
                <option>IC PM</option>
                <option>Senior PM</option>
                <option>Staff / Principal PM</option>
                <option>Group PM / Director</option>
                <option>VP / CPO</option>
              </select>
            </div>

            <div className="field">
              <label className="eyebrow mb-6" style={{ display: 'block', fontSize: 10 }}>Job description <span style={{ color: 'var(--faint)', fontWeight: 400, textTransform: 'none', letterSpacing: 0 }}>optional</span></label>
              <textarea
                className="input no-drag"
                placeholder="Paste the JD — used to tailor feedback to this company's domain"
                rows={4}
                value={form.jd_text}
                onChange={set('jd_text')}
                style={{ fontSize: 13, lineHeight: 1.6 }}
              />
            </div>

            {/* Resume status — from profile */}
            <div
              style={{
                display: 'flex', alignItems: 'center', justifyContent: 'space-between',
                padding: '11px 14px', borderRadius: 10,
                background: profileResume ? 'var(--paper-2)' : 'var(--weak-soft)',
                border: `1px solid ${profileResume ? 'var(--line)' : 'var(--weak)'}`,
                fontSize: 13,
              }}
            >
              <div className="row gap-8" style={{ alignItems: 'center' }}>
                <span style={{ fontSize: 15 }}>{profileResume ? '✓' : '!'}</span>
                <span style={{ color: profileResume ? 'var(--ink-2)' : 'var(--weak)' }}>
                  {profileResume
                    ? `Resume loaded from profile (${profileResume.split(/\s+/).filter(Boolean).length} words)`
                    : 'No resume saved — add one to improve feedback quality'}
                </span>
              </div>
              <button
                className="btn btn-plain btn-sm no-drag"
                style={{ fontSize: 11.5, color: 'var(--accent)' }}
                onClick={() => navigate('/profile')}
              >
                {profileResume ? 'Edit →' : 'Add resume →'}
              </button>
            </div>

            <div style={{ background: 'var(--paper-2)', border: '1px solid var(--line)', borderRadius: 10, padding: '13px 16px', fontSize: 13, color: 'var(--muted)', lineHeight: 1.55 }}>
              InterviewIQ will record your mic and system audio simultaneously.
              Start recording, then join your call.
            </div>

            <button
              className="btn btn-accent btn-lg no-drag"
              style={{ width: '100%', justifyContent: 'center', marginTop: 4 }}
              onClick={handleStart}
              disabled={loading}
            >
              {loading ? 'Starting…' : 'Start Recording'}
            </button>

            <p style={{ textAlign: 'center', fontSize: 12, color: 'var(--faint)' }}>
              Audio stays on your device until you tap Process.
            </p>
          </div>
        </div>
      </div>
    </div>
  )
}
