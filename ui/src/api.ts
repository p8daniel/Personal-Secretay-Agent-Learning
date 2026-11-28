export type Mode = 'workflow' | 'agent'

export type Health = {
  ok: boolean
  model?: string
  rollback_model?: string
  prompt_version?: string
  timezone?: string
  language?: string
  data_backend?: string
  hitl_required?: boolean
  work_hours?: { start: string; end: string }
  error?: string
}

export type MetricsPayload = {
  summary: {
    calls: number
    errors: number
    error_rate: number
    avg_latency_ms: number
    total_tokens: number
  }
  recent: Array<{
    step: string
    latency_ms: number
    prompt_tokens: number | null
    completion_tokens: number | null
    total_tokens: number | null
    error: boolean
    status_code: number | null
    detail: string
  }>
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, {
    headers: { 'Content-Type': 'application/json', ...(init?.headers || {}) },
    ...init,
  })
  if (!res.ok) {
    let detail = res.statusText
    try {
      const body = await res.json()
      detail = body.detail || JSON.stringify(body)
    } catch {
      /* ignore */
    }
    throw new Error(typeof detail === 'string' ? detail : JSON.stringify(detail))
  }
  return res.json() as Promise<T>
}

export const api = {
  health: () => request<Health>('/api/health'),
  metrics: () => request<MetricsPayload>('/api/metrics'),
  clearMetrics: () => request<{ ok: boolean }>('/api/metrics/clear', { method: 'POST' }),
  audit: () => request<{ lines: unknown[] }>('/api/audit'),
  memory: () =>
    request<{ dismissed_reminder_task_ids: string[]; updated_at: string | null }>(
      '/api/memory',
    ),
  agenda: (date: string, mode: Mode) =>
    request<{ result: unknown }>('/api/agenda', {
      method: 'POST',
      body: JSON.stringify({ date, mode }),
    }),
  mail: (limit: number, mode: Mode) =>
    request<{ result: unknown }>('/api/mail', {
      method: 'POST',
      body: JSON.stringify({ limit, mode }),
    }),
  remind: (date: string) =>
    request<{ result: unknown }>('/api/remind', {
      method: 'POST',
      body: JSON.stringify({ date }),
    }),
  propose: (payload: {
    request: string
    date: string
    duration_minutes?: number
    approve?: boolean
  }) =>
    request<{ result: unknown }>('/api/propose', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  organize: (payload: { date: string; request?: string; approve?: boolean }) =>
    request<{ result: unknown }>('/api/organize', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
}
