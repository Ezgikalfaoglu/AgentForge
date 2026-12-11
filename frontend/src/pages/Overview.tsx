// New project request. Owner: Nisa (FS-02). Design: /design/04-home.png
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api, ApiError } from '../services/api'
import { requestExamples } from '../data/requestExamples'
import type { BuildMode } from '../types/project'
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
      setError(e instanceof ApiError ? e.message : 'Could not reach the backend. Is it running on port 8000?')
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
