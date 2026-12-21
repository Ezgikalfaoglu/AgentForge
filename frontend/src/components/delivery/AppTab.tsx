// App tab of the Delivery studio: runs the generated web API with the page the Developer wrote for it.
// Backend: services/app_runner.py, routes /projects/{id}/app. The page is not covered by pytest; the tab says so.
import { useEffect, useState } from 'react'
import { ExternalLink, MonitorPlay, Power, ShieldCheck } from 'lucide-react'
import { api, ApiError, type AppInfo, type AppStatus } from '../../services/api'
import { Button } from '../common/Button'
import { Tag } from '../common/Tag'

export function AppTab({ projectId, info, completed }: { projectId: string; info: AppInfo | null; completed: boolean }) {
  const [status, setStatus] = useState<AppStatus | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [frameKey, setFrameKey] = useState(0)

  useEffect(() => {
    let active = true
    api.appStatus(projectId).then((s) => { if (active) setStatus(s) }).catch(() => { if (active) setStatus(null) })
    return () => { active = false }
  }, [projectId])

  if (!info || !info.available) {
    return (
      <div className="space-y-4">
        <h2 className="text-xl font-extrabold">App</h2>
        <div className="rounded-2xl border border-line bg-mist p-5 text-sm leading-relaxed text-ink-muted">
          <p className="font-semibold text-ink">No app interface for this project.</p>
          <p className="mt-1">{info?.reason ?? 'The app interface is written after the review.'}</p>
        </div>
      </div>
    )
  }

  const running = status?.status === 'running' ? status : null

  async function start() {
    setBusy(true); setError(null)
    try { setStatus(await api.startApp(projectId)); setFrameKey((k) => k + 1) }
    catch (e) { setError(e instanceof ApiError ? e.message : 'Could not start the app.') }
    finally { setBusy(false) }
  }

  async function stop() {
    setBusy(true); setError(null)
    try { await api.stopApp(projectId); setStatus({ status: 'stopped' }) }
    catch (e) { setError(e instanceof ApiError ? e.message : 'Could not stop the app.') }
    finally { setBusy(false) }
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-xl font-extrabold">App</h2>
          <p className="mt-1 max-w-2xl text-sm leading-relaxed text-ink-muted">
            The tested API, running with the web page the Developer wrote for it after the review.
            Every button on the page calls the real API.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          {running ? (
            <>
              <a className="btn-secondary inline-flex items-center gap-2 px-3" href={running.url} target="_blank" rel="noreferrer">
                <ExternalLink size={16} aria-hidden /> Open in new tab
              </a>
              <a className="btn-secondary inline-flex items-center gap-2 px-3" href={running.api_docs} target="_blank" rel="noreferrer">
                API docs
              </a>
              <Button variant="secondary" onClick={stop} disabled={busy}><Power size={16} aria-hidden /> Stop app</Button>
            </>
          ) : (
            <Button onClick={start} disabled={busy || !completed}>
              <MonitorPlay size={16} aria-hidden /> {busy ? 'Starting…' : 'Start app'}
            </Button>
          )}
        </div>
      </div>

      <div className="flex flex-wrap gap-2 text-xs">
        <Tag tone="mint"><ShieldCheck size={13} aria-hidden /> Runs without API keys, local network only</Tag>
        <Tag tone="peach">The page itself is not covered by the tests</Tag>
        {running && <Tag tone="indigo">Stops automatically at {new Date(running.stops_at * 1000).toLocaleTimeString()}</Tag>}
      </div>

      {error && <p role="alert" className="rounded-xl bg-peach-tint p-3 text-sm text-peach-text whitespace-pre-wrap">{error}</p>}

      {running ? (
        <iframe key={frameKey} title="Generated app" src={running.url}
          className="h-[640px] w-full rounded-2xl border border-line bg-white" />
      ) : (
        <div className="rounded-2xl border border-dashed border-line p-8 text-center text-sm text-ink-muted">
          <p className="font-semibold text-ink">{info.files.join(', ')}</p>
          <p className="mt-1">{info.notes || 'Start the app to use it here.'}</p>
          {!completed && <p className="mt-2">The app can be started when the project has finished.</p>}
        </div>
      )}
    </div>
  )
}
