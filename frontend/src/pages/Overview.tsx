// New project request. Owner: Nisa (FS-02; FS-10: continue where you left off). Design: /design/04-home.png
import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Check, ChevronRight, Clock, Loader, X } from 'lucide-react'
import { api, ApiError } from '../services/api'
import { requestExamples } from '../data/requestExamples'
import type { BuildMode, SessionStatus } from '../types/project'
import { Button } from '../components/common/Button'
import { Card } from '../components/common/Card'
import { Tag } from '../components/common/Tag'

const TEAM = ['Analyst', 'Architect', 'Developer', 'QA', 'Reviewer']
// Same limits as ProjectRequest in backend/schemas/models.py
const MIN_CHARS = 15
const MAX_CHARS = 1500
const MODES: { value: BuildMode; help: string }[] = [
  { value: 'quick', help: 'Up to 1 fix round' },
  { value: 'deep', help: 'Up to 3 fix rounds' },
]

function ModeToggle({ mode, onChange }: { mode: BuildMode; onChange: (m: BuildMode) => void }) {
  return (
    <div className="flex flex-col gap-2">
      <span className="text-sm font-bold">Mode</span>
      <div className="flex gap-1 rounded-btn bg-[#EEF0FB] p-1">
        {MODES.map((m) => (
          <button
            key={m.value}
            type="button"
            aria-pressed={mode === m.value}
            onClick={() => onChange(m.value)}
            className={`h-9 rounded-[11px] px-4 text-sm font-bold capitalize ${mode === m.value ? 'bg-white shadow' : 'text-ink-muted'}`}
          >
            {m.value}
          </button>
        ))}
      </div>
      <span className="help">{MODES.find((m) => m.value === mode)?.help}</span>
    </div>
  )
}

type Recent = Awaited<ReturnType<typeof api.history>>[number]

const STATUS: Record<SessionStatus, { tone: 'mint' | 'indigo' | 'peach' | 'gray' | 'lemon'; icon: typeof Check; label: string }> = {
  completed: { tone: 'mint', icon: Check, label: 'Completed' },
  running: { tone: 'indigo', icon: Loader, label: 'Running' },
  queued: { tone: 'lemon', icon: Clock, label: 'Queued' },
  failed: { tone: 'peach', icon: X, label: 'Failed' },
  cancelled: { tone: 'gray', icon: X, label: 'Cancelled' },
}

/** "today, 17:36" / "yesterday, 09:10" / "8 Dec, 17:36" in the user's time zone */
function when(iso: string, now = new Date()): string {
  const d = new Date(iso)
  const time = d.toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' })
  const day = (x: Date) => new Date(x.getFullYear(), x.getMonth(), x.getDate()).getTime()
  const diff = Math.round((day(now) - day(d)) / 86_400_000)
  if (diff === 0) return `today, ${time}`
  if (diff === 1) return `yesterday, ${time}`
  return d.toLocaleString('en-GB', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })
}

/** The last three projects, newest first. Hidden when there are none or the backend is down (the badge says so). */
function ContinueWhereYouLeftOff() {
  const [rows, setRows] = useState<Recent[] | null>(null)
  useEffect(() => {
    api.history().then((r) => setRows([...r].sort((a, b) => b.updated_at.localeCompare(a.updated_at)).slice(0, 3))).catch(() => setRows([]))
  }, [])
  if (rows === null) return <p className="help">Loading your recent projects…</p>
  if (rows.length === 0) return null
  return (
    <div className="flex flex-col gap-3">
      <div className="flex items-end justify-between">
        <h2 className="text-lg font-extrabold">Continue where you left off</h2>
        <Link to="/workspace" className="text-sm font-bold text-indigo-text hover:underline">All projects →</Link>
      </div>
      <div className="grid grid-cols-3 gap-3">
        {rows.map((p) => {
          const look = STATUS[p.status] ?? STATUS.queued
          const Icon = look.icon
          return (
            <Link key={p.id} to={`/workspace/${p.id}`} className="card group flex flex-col gap-2 border-[1.5px] border-transparent p-4 transition hover:-translate-y-0.5 hover:border-indigo">
              <span className="flex items-center gap-2">
                <Tag tone={look.tone}><Icon size={13} strokeWidth={2.8} aria-hidden />{look.label}</Tag>
                <span className="help font-semibold">{p.run_label === 'live' ? 'Live run' : 'Offline demo'} · {when(p.updated_at)}</span>
              </span>
              <span className="line-clamp-2 text-[15px] font-extrabold leading-snug">{p.title}</span>
              <span className="mt-auto flex items-center gap-1 text-[13px] font-bold text-indigo-text">Open workspace <ChevronRight size={15} aria-hidden /></span>
            </Link>
          )
        })}
      </div>
    </div>
  )
}

export default function Overview() {
  const nav = useNavigate()
  const [description, setDescription] = useState('')
  const [mode, setMode] = useState<BuildMode>('quick')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  const length = description.trim().length
  const tooShort = length < MIN_CHARS

  async function start() {
    setBusy(true); setError(null)
    try {
      const { id } = await api.startProject({ description, mode })
      nav(`/workspace/${id}`)
    } catch (e) {
      setError(e instanceof ApiError ? e.message : 'Could not start the project.')
    } finally { setBusy(false) }
  }

  return (
    <section className="flex flex-col gap-7">
      <h1 className="h1">What should the team build?</h1>

      <Card className="flex flex-col gap-5 p-6">
        <label className="flex flex-col gap-2">
          <span className="text-sm font-bold text-ink-muted">Describe the feature in plain language</span>
          <textarea
            rows={3}
            maxLength={MAX_CHARS}
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            className="resize-none rounded-xl text-[20px] font-bold"
            placeholder="e.g. Build a REST API for a book library: add a book, list books, find a book by ISBN."
          />
          <span className={`help ${tooShort ? '' : 'text-mint-text'}`}>
            {tooShort ? `At least ${MIN_CHARS} characters · ${length}/${MIN_CHARS}` : `${length}/${MAX_CHARS} characters · ready`}
          </span>
        </label>

        <div className="flex flex-wrap items-end gap-5 border-t border-dashed border-line pt-4">
          <ModeToggle mode={mode} onChange={setMode} />
          <div className="flex flex-col gap-2">
            <span className="text-sm font-bold">Team</span>
            <div className="flex gap-1.5">{TEAM.map((t) => <Tag key={t} tone="gray">{t}</Tag>)}</div>
          </div>
          <div className="flex-1" />
          <Button className="h-14 px-7 text-base" disabled={busy || tooShort} onClick={start}>
            {busy ? 'Starting…' : 'Start building →'}
          </Button>
        </div>

        {error && <p role="alert" className="rounded-xl bg-pink-tint px-4 py-3 text-sm font-semibold text-pink-text">{error}</p>}
      </Card>

      <ContinueWhereYouLeftOff />

      <div className="flex flex-col gap-3">
        <div>
          <h2 className="text-lg font-extrabold">Need an idea? Try one</h2>
          <p className="help">Click to fill the request</p>
        </div>
        <div className="grid grid-cols-4 gap-3">
          {requestExamples.map((x) => (
            <button key={x.request} type="button" onClick={() => setDescription(x.request)}
              className="card flex flex-col items-start gap-2 p-4 text-left text-[15px] font-bold">
              <Tag>{x.category}</Tag>
              {x.request}
            </button>
          ))}
        </div>
      </div>
    </section>
  )
}
