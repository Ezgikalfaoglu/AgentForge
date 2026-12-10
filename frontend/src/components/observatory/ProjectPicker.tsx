// Shown on /observatory and /traceability without a project id: pick a saved project from cards. Owner: Nisa (FS-07, FS-06).
// The defaults are the observatory texts; other pages pass their own path and words.
// Same look as the Projects page design (08-library), without the actions that belong to that page.
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { AlertCircle, Check, ChevronRight, Clock, Eye, Loader, X } from 'lucide-react'
import { api } from '../../services/api'
import type { SessionStatus } from '../../types/project'
import { Tag } from '../common/Tag'

type Row = Awaited<ReturnType<typeof api.history>>[number]

// Status: icon + word on a coloured band (NFR-08). Class names written out in full for Tailwind.
const looks: Record<SessionStatus, { tone: 'mint' | 'indigo' | 'peach' | 'gray' | 'lemon'; icon: typeof Check; label: string; band: string }> = {
  completed: { tone: 'mint',   icon: Check,  label: 'Completed', band: 'from-mint-tint to-indigo-tint' },
  running:   { tone: 'indigo', icon: Loader, label: 'Running',   band: 'from-indigo-tint to-pink-tint' },
  queued:    { tone: 'lemon',  icon: Clock,  label: 'Queued',    band: 'from-lemon-tint to-mist' },
  failed:    { tone: 'peach',  icon: X,      label: 'Failed',    band: 'from-peach-tint to-pink-tint' },
  cancelled: { tone: 'gray',   icon: X,      label: 'Cancelled', band: 'from-[#EEF0F8] to-mist' },
}

// "2026-12-08T14:36:02Z" → "8 Dec, 17:36" in the user's time zone
const when = (iso: string) => new Date(iso).toLocaleString('en-GB', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })

function ProjectCard({ p, basePath, action }: { p: Row; basePath: string; action: string }) {
  const look = looks[p.status] ?? looks.queued
  const Icon = look.icon
  return (
    <Link
      to={`${basePath}/${p.id}`}
      className="group flex flex-col overflow-hidden rounded-card border-[1.5px] border-transparent bg-white shadow-card transition hover:-translate-y-1 hover:border-indigo"
    >
      <div className={`flex h-20 items-start bg-gradient-to-br p-4 ${look.band}`}>
        <Tag tone={look.tone} className="bg-white"><Icon size={14} strokeWidth={2.8} aria-hidden />{look.label}</Tag>
      </div>
      <div className="flex flex-1 flex-col gap-2 p-5">
        <span className="help font-semibold">{p.run_label === 'live' ? 'Live run' : 'Offline demo'} · {when(p.created_at)}</span>
        <h2 className="line-clamp-2 text-[16px] font-extrabold leading-snug">{p.title}</h2>
        <span className="btn-secondary mt-auto w-full group-hover:border-indigo group-hover:text-indigo-text">
          {action} <ChevronRight size={18} aria-hidden />
        </span>
      </div>
    </Link>
  )
}

// Empty, loading and error look like a small card too.
function StateCard({ icon: Icon, title, text, tone }: { icon: typeof Eye; title: string; text: string; tone: string }) {
  return (
    <div className="card flex items-center gap-4 p-6">
      <span className={`flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl ${tone}`}><Icon size={22} aria-hidden /></span>
      <div>
        <p className="font-extrabold">{title}</p>
        <p className="help">{text}</p>
      </div>
    </div>
  )
}

interface PickerProps {
  basePath?: string
  title?: string
  subtitle?: string
  action?: string
  emptyText?: string
}

export function ProjectPicker({
  basePath = '/observatory',
  title = 'Agent observatory',
  subtitle = 'Pick a project to see what each agent received, what it returned and what it cost.',
  action = 'Open observatory',
  emptyText = 'Start a project on Home, then watch its agents here.',
}: PickerProps) {
  const [rows, setRows] = useState<Row[] | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    api.history().then(setRows).catch((e: unknown) => setError(e instanceof Error ? e.message : 'Could not load projects.'))
  }, [])

  return (
    <section className="flex flex-col gap-6">
      <header className="flex flex-col gap-1">
        <h1 className="h1">{title}</h1>
        <p className="text-ink-muted">{subtitle}</p>
      </header>
      {error && <StateCard icon={AlertCircle} tone="bg-peach-tint text-peach-text" title="Couldn't reach the backend" text={error} />}
      {!error && !rows && <StateCard icon={Loader} tone="bg-indigo-tint text-indigo-text" title="Loading your projects…" text="This takes a moment." />}
      {rows?.length === 0 && (
        <Link to="/"><StateCard icon={Eye} tone="bg-indigo-tint text-indigo-text" title="Nothing here yet" text={emptyText} /></Link>
      )}
      {rows && rows.length > 0 && (
        <div className="grid grid-cols-3 gap-5">
          {rows.map((p) => <ProjectCard key={p.id} p={p} basePath={basePath} action={action} />)}
        </div>
      )}
    </section>
  )
}
