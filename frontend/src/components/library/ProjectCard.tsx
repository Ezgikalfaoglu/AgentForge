import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Check, Pencil, Star, X } from 'lucide-react'
import { Card } from '../common/Card'
import { Tag } from '../common/Tag'
import { ExportMenu } from '../ExportMenu'
import { ProjectDeleteButton } from './ProjectDeleteControls'
import { projectDate, projectPath, statusLooks, type LibraryProject } from './libraryModel'

const heroLooks = {
  queued: ['from-lemon-tint to-mist', '#C9B45D', '#FFD23F'],
  running: ['from-peach-tint to-pink-tint', '#FF8A5B', '#FF5C9A'],
  completed: ['from-mint-tint to-indigo-tint', '#5B5BFF', '#2DD4A4'],
  failed: ['from-pink-tint to-mist', '#B46B91', '#FF5C9A'],
  cancelled: ['from-[#EEF0F8] to-mist', '#929ABB', '#B4B9D6'],
}

function CanopyArt({ status }: { status: LibraryProject['status'] }) {
  const [, stroke, leaf] = heroLooks[status]
  return <svg viewBox="0 0 200 110" className="h-24 w-44" aria-hidden="true">
    <g fill="none" stroke={stroke} strokeWidth="3" strokeLinecap="round">
      <path d="M100 94 V65 Q100 53 50 43 M100 65 Q100 50 150 43 M100 65 V37 M50 43 L35 21 M50 43 L70 21 M150 43 L130 21 M150 43 L165 21 M100 37 L88 17 M100 37 L112 17" />
    </g>
    <g fill={leaf}>{[35, 70, 88, 112, 130, 165].map((x) => <circle key={x} cx={x} cy={x === 88 || x === 112 ? 16 : 21} r="6" />)}</g>
    <rect x="70" y="91" width="60" height="15" rx="7.5" fill={stroke} />
  </svg>
}

export function ProjectCard({ project, update, remove }: {
  project: LibraryProject
  update: (id: string, changes: { title?: string; favorite?: boolean }) => Promise<boolean>
  remove: (id: string, title: string) => Promise<void>
}) {
  const [editing, setEditing] = useState(false)
  const [title, setTitle] = useState(project.title)
  const [busy, setBusy] = useState(false)
  const look = statusLooks[project.status]
  const path = projectPath(project)

  async function change(changes: { title?: string; favorite?: boolean }) {
    setBusy(true)
    try {
      return await update(project.id, changes)
    } finally {
      setBusy(false)
    }
  }

  return <Card className="flex min-w-0 flex-col overflow-hidden">
    <Link to={path} aria-label={`Open ${project.title}`}
      className={`relative flex h-36 items-end justify-center bg-gradient-to-br pb-2 ${heroLooks[project.status][0]}`}>
      <span className="absolute left-3 top-3"><Tag tone={look.tone}><span aria-hidden>●</span>{look.label}</Tag></span>
      <CanopyArt status={project.status} />
    </Link>
    <div className="flex flex-1 flex-col gap-3 p-5">
      <div className="flex items-center justify-between gap-2">
        <span className="help font-bold">{project.run_label === 'live' ? 'Live run' : 'Offline demo'} · {projectDate(project.updated_at)}</span>
        <button type="button" disabled={busy} aria-label={`${project.favorite ? 'Remove from' : 'Add to'} favorites: ${project.title}`}
          aria-pressed={Boolean(project.favorite)} onClick={() => void change({ favorite: !project.favorite })}
          className="rounded-btn p-2 text-lemon-text hover:bg-lemon-tint disabled:opacity-50">
          <Star size={20} fill={project.favorite ? '#FFD23F' : 'none'} aria-hidden />
        </button>
      </div>
      {editing ? <form className="flex flex-wrap gap-2" onSubmit={async (event) => {
        event.preventDefault()
        if (title.trim() && await change({ title: title.trim() })) setEditing(false)
      }}>
        <label className="w-full text-sm font-bold" htmlFor={`title-${project.id}`}>Project name</label>
        <input id={`title-${project.id}`} className="field" value={title} onChange={(e) => setTitle(e.target.value)} autoFocus required />
        <button className="btn-primary" disabled={busy || !title.trim()}><Check size={16} aria-hidden />Save</button>
        <button type="button" className="btn-secondary" disabled={busy} onClick={() => setEditing(false)}><X size={16} aria-hidden />Cancel</button>
      </form> : <Link to={path} className="break-words text-[17px] font-extrabold leading-snug hover:text-indigo-text">{project.title}</Link>}
      <div className="mt-auto flex flex-wrap items-center gap-2 border-t border-[#EEF0F8] pt-3">
        <Link to={path} className="btn-secondary flex-1">{project.status === 'completed' ? 'Open delivery' : 'Open workspace'}</Link>
        <button type="button" className="btn-secondary px-3" aria-label={`Rename ${project.title}`} disabled={busy}
          onClick={() => { setTitle(project.title); setEditing(true) }}><Pencil size={16} aria-hidden /></button>
        <ProjectDeleteButton id={project.id} title={project.title} remove={remove} />
        <ExportMenu sessionId={project.id} compact />
      </div>
    </div>
  </Card>
}
