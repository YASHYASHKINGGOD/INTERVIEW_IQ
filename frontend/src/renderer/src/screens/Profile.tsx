import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import TopNav from '../components/TopNav'

export default function Profile() {
  const navigate = useNavigate()
  const [resumeText, setResumeText] = useState('')
  const [name, setName] = useState('')
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [saved, setSaved] = useState(false)

  useEffect(() => {
    let cancelled = false
    function load(attempt = 0) {
      window.api.profile.get()
        .then(p => {
          if (cancelled) return
          setResumeText(p.resume_text ?? '')
          setName(p.name ?? '')
          setLoading(false)
        })
        .catch(() => {
          if (cancelled) return
          if (attempt < 8) setTimeout(() => load(attempt + 1), 500)
          else setLoading(false)
        })
    }
    load()
    return () => { cancelled = true }
  }, [])

  async function handleSave() {
    setSaving(true)
    setSaved(false)
    try {
      await window.api.profile.save({ resume_text: resumeText, name })
      setSaved(true)
      setTimeout(() => setSaved(false), 2000)
    } catch {
      // silently allow retry
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="app-shell">
      <div className="titlebar" />
      <TopNav />

      <div className="page-content">
        <div className="page-inner" style={{ maxWidth: 600 }}>

          <button className="btn btn-plain no-drag mb-24" style={{ marginLeft: -8 }} onClick={() => navigate('/')}>
            ← Back
          </button>

          <div className="eyebrow mb-8">Profile</div>
          <h1 className="display" style={{ fontSize: 34, marginBottom: 8 }}>Your resume</h1>
          <p className="lede mt-4 mb-32" style={{ maxWidth: 480 }}>
            Saved once, used in every interview. The pipeline cross-references your answers against this resume automatically.
          </p>

          {loading ? (
            <p style={{ color: 'var(--muted)', fontSize: 14 }}>Loading…</p>
          ) : (
            <div className="col gap-16">
              <div className="field">
                <label className="eyebrow mb-8" style={{ display: 'block', fontSize: 10 }}>Name (optional)</label>
                <input
                  className="input no-drag"
                  placeholder="e.g. Yash Kumar"
                  value={name}
                  onChange={e => { setName(e.target.value); setSaved(false) }}
                  style={{ fontSize: 14 }}
                />
              </div>

              <div className="field">
                <div className="row" style={{ justifyContent: 'space-between', alignItems: 'baseline', marginBottom: 8 }}>
                  <label className="eyebrow" style={{ fontSize: 10 }}>Resume text</label>
                  {resumeText && (
                    <span style={{ fontSize: 11, color: 'var(--muted)' }}>
                      {resumeText.split(/\s+/).filter(Boolean).length} words
                    </span>
                  )}
                </div>
                <textarea
                  className="input no-drag selectable"
                  placeholder="Paste your full resume here — plain text works best. Used to tailor question-level feedback to your actual experience."
                  rows={16}
                  value={resumeText}
                  onChange={e => { setResumeText(e.target.value); setSaved(false) }}
                  style={{ fontSize: 13, lineHeight: 1.6, resize: 'vertical' }}
                />
              </div>

              <div className="row gap-10" style={{ justifyContent: 'flex-end', alignItems: 'center' }}>
                {saved && (
                  <span style={{ fontSize: 12.5, color: 'var(--strong)' }}>✓ Saved</span>
                )}
                <button
                  className="btn btn-accent no-drag"
                  onClick={handleSave}
                  disabled={saving}
                  style={{ fontSize: 13.5, padding: '9px 22px' }}
                >
                  {saving ? 'Saving…' : 'Save resume'}
                </button>
              </div>

              {resumeText && (
                <div style={{ padding: '12px 16px', background: 'var(--paper-2)', borderRadius: 10, border: '1px solid var(--line)', fontSize: 13, color: 'var(--muted)' }}>
                  This resume will be automatically included in all future interview analyses. You don't need to paste it again.
                </div>
              )}
            </div>
          )}

        </div>
      </div>
    </div>
  )
}
