// Research Launchpad. Owner: Nisa (FS-02). Design: /design/04-home.png
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api, ApiError } from '../services/api'
import { researchExamples } from '../data/researchExamples'
import type { ResearchMode } from '../types/research'

export default function Overview() {
  const nav = useNavigate()
  const [question, setQuestion] = useState('')
  const [mode, setMode] = useState<ResearchMode>('quick')
  const [branches, setBranches] = useState(3)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  async function start() {
    setBusy(true); setError(null)
    try {
      const { id } = await api.startResearch({ question, mode, branches })
      nav(`/workspace/${id}`)
    } catch (e) {
      setError(e instanceof ApiError ? e.message : 'Could not reach the backend. Is it running on port 8000?')
    } finally { setBusy(false) }
  }

  return (
    <section className="flex flex-col gap-7">
      <h1 className="h1">What do you want to research?</h1>
      <div className="card flex flex-col gap-5 p-6">
        <label className="flex flex-col gap-2"><span className="text-sm font-bold text-ink-muted">Your research question</span>
          <textarea rows={2} value={question} onChange={(e) => setQuestion(e.target.value)} className="resize-none text-[22px] font-bold outline-none"
            placeholder="e.g. How does explainable AI improve trust in automated systems?" /></label>
        <div className="flex flex-wrap items-end gap-5 border-t border-dashed border-line pt-4">
          <div className="flex flex-col gap-2"><span className="text-sm font-bold">Depth</span>
            <div className="flex gap-1 rounded-btn bg-[#EEF0FB] p-1">{(['quick', 'deep'] as const).map((m) => (
              <button key={m} onClick={() => setMode(m)} className={`h-9 rounded-[11px] px-4 text-sm font-bold capitalize ${mode === m ? 'bg-white shadow' : 'text-ink-muted'}`}>{m}</button>))}</div></div>
          <label className="flex flex-col gap-2"><span className="text-sm font-bold">Branches</span>
            <select className="field h-11 w-28" value={branches} onChange={(e) => setBranches(Number(e.target.value))}>{[3, 4, 5].map((n) => <option key={n}>{n}</option>)}</select></label>
          <div className="flex-1" />
          <button className="btn-primary h-14 px-7 text-base" disabled={busy || question.trim().length < 10} onClick={start}>{busy ? 'Starting…' : 'Start research →'}</button>
        </div>
        {error && <p role="alert" className="rounded-xl bg-pink-tint px-4 py-3 text-sm font-semibold text-pink-text">{error}</p>}
      </div>
      <div className="grid grid-cols-4 gap-3">{researchExamples.map((x) => (
        <button key={x.question} onClick={() => setQuestion(x.question)} className="card p-4 text-left text-[15px] font-bold">
          <span className="tag mb-2 bg-indigo-tint text-indigo-text">{x.category}</span><br />{x.question}</button>))}</div>
    </section>
  )
}
