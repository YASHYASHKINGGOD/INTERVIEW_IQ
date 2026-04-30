import { contextBridge, ipcRenderer } from 'electron'

const SERVER_PORT = 37421
const BASE = `http://127.0.0.1:${SERVER_PORT}/api`

contextBridge.exposeInMainWorld('api', {
  baseUrl: BASE,

  health: (): Promise<boolean> => ipcRenderer.invoke('server:health'),

  recording: {
    start: (body: {
      session_name?: string
      role?: string
      company?: string
      seniority?: string
      jd_text?: string
      resume_text?: string
      device?: string | null
    }) =>
      fetch(`${BASE}/recording/start`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      }).then(r => r.json()),

    stop: () =>
      fetch(`${BASE}/recording/stop`, { method: 'POST' }).then(r => r.json()),

    pause: () =>
      fetch(`${BASE}/recording/pause`, { method: 'POST' }).then(r => r.json()),

    resume: () =>
      fetch(`${BASE}/recording/resume`, { method: 'POST' }).then(r => r.json()),
  },

  sessions: {
    list: () => fetch(`${BASE}/sessions`).then(r => r.json()),
    delete: (sessionId: string) =>
      fetch(`${BASE}/sessions/${sessionId}`, { method: 'DELETE' }).then(r => r.json()),
    updateContext: (sessionId: string, body: {
      role?: string
      company?: string
      seniority?: string
    }) =>
      fetch(`${BASE}/sessions/${sessionId}/context`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      }).then(r => r.json()),
  },

  process: {
    start: (sessionId: string, body: {
      assemblyai_api_key?: string
      speaker_map?: Record<string, string>
      role?: string
      company?: string
      jd_text?: string
      resume_text?: string
    }) =>
      fetch(`${BASE}/process/${sessionId}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      }).then(r => r.json()),

    fromTranscript: (sessionId: string, body: {
      transcript_filename?: string
      candidate_speaker?: string
      role?: string
      company?: string
      jd_text?: string
      resume_text?: string
    }) =>
      fetch(`${BASE}/process/${sessionId}/from-transcript`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      }).then(r => r.json()),

    status: (sessionId: string) =>
      fetch(`${BASE}/process/${sessionId}/status`).then(r => r.json()),

    setSpeakerMap: (sessionId: string, speakerMap: Record<string, string>) =>
      fetch(`${BASE}/process/${sessionId}/speaker-map`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ speaker_map: speakerMap }),
      }).then(r => r.json()),

    reanalyse: (sessionId: string, candidateSpeaker: string) =>
      fetch(`${BASE}/process/${sessionId}/reanalyse`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ candidate_speaker: candidateSpeaker }),
      }).then(r => r.json()),
  },

  report: {
    get: (sessionId: string) =>
      fetch(`${BASE}/report/${sessionId}`).then(r => r.json()),
  },

  profile: {
    get: () => fetch(`${BASE}/profile`).then(r => r.json()),
    save: (body: { resume_text: string; name: string }) =>
      fetch(`${BASE}/profile`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      }).then(r => r.json()),
  },

  annotations: {
    get: (sessionId: string) =>
      fetch(`${BASE}/annotations/${sessionId}`).then(r => r.json()),
    save: (sessionId: string, body: {
      thread_id: number | null
      selected_text: string
      comment: string
      annotation_type: string
    }) =>
      fetch(`${BASE}/annotations/${sessionId}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      }).then(r => r.json()),
    delete: (sessionId: string, annotationId: string) =>
      fetch(`${BASE}/annotations/${sessionId}/${annotationId}`, { method: 'DELETE' }).then(r => r.json()),
  },

  feedback: {
    get: (sessionId: string) =>
      fetch(`${BASE}/feedback/${sessionId}`).then(r => r.json()),
    save: (sessionId: string, body: {
      thread_id: number | null
      rating: string
      tags: string[]
      comment: string
    }) =>
      fetch(`${BASE}/feedback/${sessionId}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      }).then(r => r.json()),
  },

  transcript: {
    get: (sessionId: string) =>
      fetch(`${BASE}/transcript/${sessionId}`).then(r => r.json()),
  },
})
