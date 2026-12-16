// Owner: Melike. Design: docs/design/preview/08-library.html
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Plus, Search, Star } from 'lucide-react'
import { api } from '../services/api'
import type { SessionStatus } from '../types/project'
import { ProjectCard } from '../components/library/ProjectCard'
import { ProjectDeleteNotices, useProjectDeletion } from '../components/library/ProjectDeleteControls'
import { updateProject } from '../components/library/projectUpdates'
import { historyArgs, libraryView, scheduleSearch, statusLooks, type LibraryProject } from '../components/library/libraryModel'

export default function ProjectLibrary() {
  const [query, setQuery] = useState('')
  const [search, setSearch] = useState('')
  const [status, setStatus] = useState<SessionStatus | ''>('')
  const [favorites, setFavorites] = useState(false)
  const [revision, setRevision] = useState(0)
  const [rows, setRows] = useState<LibraryProject[]>([])
  const [loading, setLoading] = useState(true)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [feedback, setFeedback] = useState<{ text: string; error: boolean } | null>(null)
  const refresh = () => setRevision((n) => n + 1)
  const deletion = useProjectDeletion(refresh)

  useEffect(() => scheduleSearch(query, setSearch), [query])

  useEffect(() => {
    let active = true
    setLoading(true)
    setLoadError(null)
    api.history(...historyArgs({ query: search, status, favorites })).then((result) => {
      if (active) { setRows(result); setLoading(false) }
    }).catch((e: unknown) => {
      if (active) {
        setLoadError(e instanceof Error ? e.message : 'Could not load projects')
        setRows([])
        setLoading(false)
      }
    })
    return () => { active = false }
  }, [search, status, favorites, revision])

  useEffect(() => {
    if (!feedback) return
    const timer = window.setTimeout(() => setFeedback(null), 4000)
    return () => window.clearTimeout(timer)
  }, [feedback])

  async function update(id: string, changes: { title?: string; favorite?: boolean }) {
    try {
      await updateProject(id, changes)
      setFeedback({ text: changes.title !== undefined ? 'Project renamed' : changes.favorite ? 'Added to favorites' : 'Removed from favorites', error: false })
      refresh()
      return true
    } catch (e) {
      setFeedback({ text: e instanceof Error ? e.message : 'Could not update project', error: true })
      return false
    }
  }

  const filtered = Boolean(search || status || favorites)
  const view = libraryView(loading, loadError, rows.length, filtered)
  return <section className="flex min-w-0 flex-col gap-6">
    <header className="flex flex-wrap items-end justify-between gap-4">
      <div><h1 className="h1">Your projects</h1><p className="mt-1 text-ink-muted">Every request the team built, with its code, tests and review.</p></div>
      <Link to="/" className="btn-primary"><Plus size={18} aria-hidden />New project</Link>
    </header>
    <div className="flex flex-wrap items-center justify-between gap-4">
      <div role="group" aria-label="Project collection" className="flex gap-2">
        {[false, true].map((value) => <button key={String(value)} type="button" aria-pressed={favorites === value}
          className={`rounded-full border-[1.5px] px-4 py-2 text-sm font-bold ${favorites === value ? 'border-indigo bg-indigo-tint text-indigo-text' : 'border-line bg-white text-ink-muted'}`}
          onClick={() => setFavorites(value)}>{value && <Star size={14} className="mr-1 inline" aria-hidden />}{value ? 'Favorites' : 'All'}</button>)}
      </div>
      <div className="flex w-full flex-wrap items-center gap-3 sm:w-auto">
        <label className="relative min-w-0 flex-1 sm:w-64 sm:flex-none">
          <span className="sr-only">Search projects</span><Search size={18} className="pointer-events-none absolute left-3 top-3 text-ink-muted" aria-hidden />
          <input className="field h-11 pl-10" type="search" placeholder="Search projects" value={query} onChange={(e) => setQuery(e.target.value)} />
        </label>
        <label className="flex items-center gap-2 text-sm font-bold"><span>Status</span>
          <select className="field h-11 w-auto" value={status} onChange={(e) => setStatus(e.target.value as SessionStatus | '')}>
            <option value="">All statuses</option>
            {(Object.keys(statusLooks) as SessionStatus[]).map((s) => <option key={s} value={s}>{statusLooks[s].label}</option>)}
          </select>
        </label>
      </div>
    </div>
    {feedback && <p role={feedback.error ? 'alert' : 'status'} className={`rounded-btn px-4 py-3 font-semibold ${feedback.error ? 'bg-pink-tint text-pink-text' : 'bg-mint-tint text-mint-text'}`}>{feedback.text}</p>}
    <ProjectDeleteNotices receipts={deletion.receipts} error={deletion.error} undo={deletion.undo} />
    <div aria-busy={loading}>
      {view === 'loading' ? <p role="status" className="card p-6 text-ink-muted">Loading projects…</p> : view === 'error' ?
        <div role="alert" className="rounded-card bg-pink-tint p-6 text-pink-text"><p className="font-bold">Could not load projects</p><p>{loadError}</p><button className="btn-secondary mt-3" onClick={refresh}>Retry</button></div> :
        view === 'empty' || view === 'noResults' ? <div className="card flex flex-col items-start gap-3 p-6">
          <h2 className="text-xl font-extrabold">{filtered ? 'No matching projects' : 'No projects yet'}</h2>
          <p className="text-ink-muted">{filtered ? 'Try a different search or clear your filters.' : 'Start a project to see it here.'}</p>
          {filtered ? <button className="btn-secondary" onClick={() => { setQuery(''); setSearch(''); setStatus(''); setFavorites(false) }}>Clear filters</button> : <Link to="/" className="btn-primary">New project</Link>}
        </div> : <div className="grid grid-cols-[repeat(auto-fill,minmax(min(100%,280px),1fr))] gap-[18px]">
          {rows.map((project) => <ProjectCard key={project.id} project={project} update={update} remove={deletion.remove} />)}
        </div>}
    </div>
  </section>
}
