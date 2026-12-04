// New project request. Owner: Nisa (FS-02). Design: /design/04-home.png
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api, ApiError } from '../services/api'
import { requestExamples } from '../data/requestExamples'
import type { BuildMode } from '../types/project'
import { Tag } from '../components/common/Tag'

const TEAM = ['Analyst', 'Architect', 'Developer', 'QA', 'Reviewer']

export default function Overview() {
  const nav = useNavigate()
  const [description, setDescription] = useState('')
  const [mode, setMode] = useState<BuildMode>('quick')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  async function start() {
    setBusy(true); setError(null)
    try {
      const { id } = await api.startProject({ description, mode })
      nav(`/workspace/${id}`)
    } catch (e) {
      setError(e instanceof ApiError ? e.message : 'Could not reach the backend. Is it running on port 8000?')
    } finally { setBusy(false) }
  }

  return (
    <section className="flex flex-col gap-7">
      <h1 className="h1">What should the team build?</h1>
      <div className="card flex flex-col gap-5 p-6">
        <label className="flex flex-col gap-2"><span className="text-sm font-bold text-ink-muted">Describe the feature in plain language</span>
          <textarea rows={3} value={description} onChange={(e) => setDescription(e.target.value)} className="resize-none text-[20px] font-bold outline-none"
            placeholder="e.g. Build a REST API for a book library: add a book, list books, find a book by ISBN." /></label>
        <div className="flex flex-wrap items-end gap-5 border-t border-dashed border-line pt-4">
          <div className="flex flex-col gap-2"><span className="text-sm font-bold">Mode</span>
            <div className="flex gap-1 rounded-btn bg-[#EEF0FB] p-1">{(['quick', 'deep'] as const).map((m) => (
              <button key={m} onClick={() => setMode(m)} className={`h-9 rounded-[11px] px-4 text-sm font-bold capitalize ${mode === m ? 'bg-white shadow' : 'text-ink-muted'}`}>{m}</button>))}</div>
            <span className="help">{mode === 'quick' ? 'Up to 1 fix round' : 'Up to 3 fix rounds'}</span></div>
          <div className="flex flex-col gap-2"><span className="text-sm font-bold">Team</span>
            <div className="flex gap-1.5">{TEAM.map((t) => <span key={t} className="tag bg-mist text-ink-muted">{t}</span>)}</div></div>
          <div className="flex-1" />
          <button className="btn-primary h-14 px-7 text-base" disabled={busy || description.trim().length < 15} onClick={start}>{busy ? 'Starting…' : 'Start building →'}</button>
        </div>
        {error && <p role="alert" className="rounded-xl bg-pink-tint px-4 py-3 text-sm font-semibold text-pink-text">{error}</p>}
      </div>
      <div className="grid grid-cols-4 gap-3">{requestExamples.map((x) => (
        <button key={x.request} onClick={() => setDescription(x.request)} className="card p-4 text-left text-[15px] font-bold">
          <Tag className="mb-2">{x.category}</Tag><br />{x.request}</button>))}</div>
    </section>
  )
}
