/// <reference types="vite/client" />

interface Window {
  api: {
    baseUrl: string
    health: () => Promise<boolean>

    recording: {
      start: (body: {
        session_name?: string
        role?: string
        company?: string
        seniority?: string
        jd_text?: string
        resume_text?: string
        device?: string | null
      }) => Promise<{ ok: boolean; session_id: string; session_name: string } | { detail: string }>
      stop: () => Promise<{ ok: boolean; session_id: string } | { detail: string }>
    }

    sessions: {
      list: () => Promise<{
        sessions: Array<{
          session_id: string
          session_name: string
          role: string
          company: string
          date: string
          created_at: string
          status: string
          duration_seconds: number
          chunk_count: number
          has_report: boolean
          overall_score: number | null
          question_count: number | null
          has_text_transcript: boolean
          text_transcript_filename: string | null
        }>
      }>
      delete: (sessionId: string) => Promise<{ ok: boolean; deleted: string }>
      updateContext: (sessionId: string, body: {
        role?: string
        company?: string
        seniority?: string
      }) => Promise<{ ok: boolean; context: Record<string, string> }>
    }

    process: {
      start: (
        sessionId: string,
        body: {
          assemblyai_api_key?: string
          speaker_map?: Record<string, string>
          role?: string
          company?: string
          jd_text?: string
          resume_text?: string
        }
      ) => Promise<{ ok: boolean } | { detail: string }>

      fromTranscript: (
        sessionId: string,
        body: {
          transcript_filename?: string
          candidate_speaker?: string
          role?: string
          company?: string
          jd_text?: string
          resume_text?: string
        }
      ) => Promise<{ ok: boolean } | { detail: string }>

      status: (sessionId: string) => Promise<{
        stage: string
        progress: number
        error: string | null
        speakers: string[]
      }>

      setSpeakerMap: (
        sessionId: string,
        speakerMap: Record<string, string>
      ) => Promise<{ ok: boolean }>
    }

    report: {
      get: (sessionId: string) => Promise<Record<string, unknown>>
    }

    profile: {
      get: () => Promise<{ resume_text?: string; name?: string }>
      save: (body: { resume_text: string; name: string }) => Promise<{ ok: boolean; profile: { resume_text: string; name: string } }>
    }

    annotations: {
      get: (sessionId: string) => Promise<{ annotations: Array<{ id: string; thread_id: number | null; selected_text: string; comment: string; annotation_type: string; ts: string }> }>
      save: (sessionId: string, body: { thread_id: number | null; selected_text: string; comment: string; annotation_type: string }) => Promise<{ ok: boolean }>
      delete: (sessionId: string, annotationId: string) => Promise<{ ok: boolean }>
    }

    feedback: {
      get: (sessionId: string) => Promise<{ feedback: Array<{ thread_id: number | null; rating: string; tags: string[]; comment: string; ts: string }> }>
      save: (sessionId: string, body: { thread_id: number | null; rating: string; tags: string[]; comment: string }) => Promise<{ ok: boolean }>
    }
  }
}
