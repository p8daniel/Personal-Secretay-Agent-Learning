import { useCallback, useEffect, useMemo, useState } from 'react'
import { api, type Health, type MetricsPayload, type Mode } from './api'
import './App.css'

type PendingHitl = {
  kind: 'propose' | 'organize'
  date: string
  request: string
  duration_minutes?: number
  proposal: unknown
}

export default function App() {
  const [date, setDate] = useState('2026-11-25')
  const [mode, setMode] = useState<Mode>('workflow')
  const [proposeText, setProposeText] = useState(
    '30 min with Alex on 2026-12-01 afternoon',
  )
  const [proposeDate, setProposeDate] = useState('2026-12-01')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [result, setResult] = useState<unknown>(null)
  const [pending, setPending] = useState<PendingHitl | null>(null)
  const [health, setHealth] = useState<Health | null>(null)
  const [metrics, setMetrics] = useState<MetricsPayload | null>(null)
  const [audit, setAudit] = useState<unknown[]>([])
  const [dismissed, setDismissed] = useState<string[]>([])

  const refreshMonitor = useCallback(async () => {
    const [m, a, mem] = await Promise.all([
      api.metrics(),
      api.audit(),
      api.memory(),
    ])
    setMetrics(m)
    setAudit(a.lines || [])
    setDismissed(mem.dismissed_reminder_task_ids || [])
  }, [])

  useEffect(() => {
    api.health().then(setHealth).catch((e) => setError(String(e.message || e)))
    refreshMonitor().catch(() => undefined)
  }, [refreshMonitor])

  useEffect(() => {
    const es = new EventSource('/api/metrics/stream')
    es.onmessage = (ev) => {
      try {
        setMetrics(JSON.parse(ev.data) as MetricsPayload)
      } catch {
        /* ignore */
      }
    }
    es.onerror = () => {
      /* proxy/API may be down; keep last metrics */
    }
    return () => es.close()
  }, [])

  const run = async (fn: () => Promise<unknown>) => {
    setBusy(true)
    setError(null)
    try {
      const out = await fn()
      setResult(out)
      await refreshMonitor()
      return out
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e))
      return null
    } finally {
      setBusy(false)
    }
  }

  const onAgenda = () =>
    run(async () => {
      setPending(null)
      const { result: r } = await api.agenda(date, mode)
      return r
    })

  const onMail = () =>
    run(async () => {
      setPending(null)
      const { result: r } = await api.mail(5, mode)
      return r
    })

  const onRemind = () =>
    run(async () => {
      setPending(null)
      const { result: r } = await api.remind(date)
      return r
    })

  const onPropose = () =>
    run(async () => {
      const { result: r } = await api.propose({
        request: proposeText,
        date: proposeDate,
        approve: false,
      })
      const proposal = (r as { proposal?: unknown })?.proposal ?? r
      setPending({
        kind: 'propose',
        date: proposeDate,
        request: proposeText,
        proposal,
      })
      return r
    })

  const onOrganize = () =>
    run(async () => {
      const { result: r } = await api.organize({ date, approve: false })
      const proposal = (r as { proposal?: unknown })?.proposal ?? r
      setPending({
        kind: 'organize',
        date,
        request: `Organize calendar for ${date}`,
        proposal,
      })
      return r
    })

  const onApprove = () => {
    if (!pending) return
    run(async () => {
      const { result: r } =
        pending.kind === 'propose'
          ? await api.propose({
              request: pending.request,
              date: pending.date,
              approve: true,
            })
          : await api.organize({
              date: pending.date,
              request: pending.request,
              approve: true,
            })
      setPending(null)
      return r
    })
  }

  const summary = metrics?.summary
  const healthLine = useMemo(() => {
    if (!health) return 'Connecting…'
    if (!health.ok) return health.error || 'API not ready (check .env key)'
    return `${health.model} · ${health.timezone} · HITL ${health.hitl_required ? 'on' : 'off'}`
  }, [health])

  return (
    <div className="page">
      <div className="atmosphere" aria-hidden />
      <header className="hero">
        <p className="brand">Secretary</p>
        <h1>Local console</h1>
        <p className="lede">
          Run fixture-backed jobs, confirm calendar writes, and watch metrics —
          without leaving the browser.
        </p>
        <p className="meta">{healthLine}</p>
      </header>

      <section className="run" aria-label="Run jobs">
        <div className="controls">
          <label>
            Date
            <input type="date" value={date} onChange={(e) => setDate(e.target.value)} />
          </label>
          <label>
            Mode
            <select
              value={mode}
              onChange={(e) => setMode(e.target.value as Mode)}
            >
              <option value="workflow">workflow</option>
              <option value="agent">agent</option>
            </select>
          </label>
        </div>
        <div className="actions">
          <button type="button" disabled={busy} onClick={onAgenda}>
            Agenda
          </button>
          <button type="button" disabled={busy} onClick={onMail}>
            Mail
          </button>
          <button type="button" disabled={busy} onClick={onRemind}>
            Remind
          </button>
          <button type="button" disabled={busy} onClick={onOrganize}>
            Organize
          </button>
        </div>
        <div className="propose-row">
          <label className="grow">
            Propose schedule
            <input
              value={proposeText}
              onChange={(e) => setProposeText(e.target.value)}
              placeholder="Natural language meeting request"
            />
          </label>
          <label>
            On
            <input
              type="date"
              value={proposeDate}
              onChange={(e) => setProposeDate(e.target.value)}
            />
          </label>
          <button type="button" disabled={busy} onClick={onPropose}>
            Propose
          </button>
        </div>
        {error && <p className="error">{error}</p>}
        {busy && <p className="status">Running…</p>}
        {pending && (
          <div className="hitl">
            <h2>HITL — review before apply</h2>
            <p>
              Proposal only so far. Approving will re-run with{' '}
              <code>approve=true</code> (same as CLI <code>--approve</code>).
            </p>
            <pre>{JSON.stringify(pending.proposal, null, 2)}</pre>
            <button type="button" className="danger" disabled={busy} onClick={onApprove}>
              Approve &amp; apply
            </button>
            <button type="button" className="ghost" disabled={busy} onClick={() => setPending(null)}>
              Dismiss
            </button>
          </div>
        )}
        {result != null && (
          <div className="result">
            <h2>Result</h2>
            <pre>{JSON.stringify(result, null, 2)}</pre>
          </div>
        )}
      </section>

      <section className="monitor" aria-label="Monitor">
        <div className="monitor-head">
          <h2>Monitor</h2>
          <div className="monitor-actions">
            <button type="button" className="ghost" onClick={() => refreshMonitor()}>
              Refresh
            </button>
            <button
              type="button"
              className="ghost"
              onClick={() => api.clearMetrics().then(refreshMonitor)}
            >
              Clear metrics
            </button>
          </div>
        </div>
        <div className="stats">
          <div>
            <span>Calls</span>
            <strong>{summary?.calls ?? 0}</strong>
          </div>
          <div>
            <span>Errors</span>
            <strong>{summary?.errors ?? 0}</strong>
          </div>
          <div>
            <span>Avg latency</span>
            <strong>{summary?.avg_latency_ms ?? 0} ms</strong>
          </div>
          <div>
            <span>Tokens</span>
            <strong>{summary?.total_tokens ?? 0}</strong>
          </div>
        </div>
        <h3>Recent calls</h3>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Step</th>
                <th>ms</th>
                <th>Tokens</th>
                <th>Err</th>
              </tr>
            </thead>
            <tbody>
              {(metrics?.recent || [])
                .slice()
                .reverse()
                .map((r, i) => (
                  <tr key={`${r.step}-${i}`}>
                    <td>{r.step}</td>
                    <td>{r.latency_ms}</td>
                    <td>{r.total_tokens ?? '—'}</td>
                    <td>{r.error ? '1' : '0'}</td>
                  </tr>
                ))}
            </tbody>
          </table>
        </div>
        <h3>Audit log</h3>
        <pre className="audit">{JSON.stringify(audit.slice(-15), null, 2)}</pre>
        <h3>Dismissed reminders</h3>
        <p className="muted">
          {dismissed.length ? dismissed.join(', ') : 'None'}
        </p>
      </section>
    </div>
  )
}
