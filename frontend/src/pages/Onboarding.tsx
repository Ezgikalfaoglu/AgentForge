import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { ArrowLeft, ArrowRight, BarChart3, Code2, ClipboardCheck, Layers, ShieldCheck } from 'lucide-react'
import { Logo } from '../components/layout/Logo'
import { Button } from '../components/common/Button'
import { Card } from '../components/common/Card'
import { Tag } from '../components/common/Tag'
import { HealthPanel, ModePicker } from '../components/settings/SettingsControls'
import { readPreferences, savePreferences } from '../components/settings/preferences'

const steps = ['Meet the agents', 'Backend connection', 'Default settings']
const agents = [
  { name: 'Analyst', description: 'Turns your request into user stories and acceptance criteria.', icon: BarChart3, color: 'bg-indigo-tint text-indigo-text' },
  { name: 'Architect', description: 'Plans the components, files and interfaces for the project.', icon: Layers, color: 'bg-lemon-tint text-lemon-text' },
  { name: 'Developer', description: 'Writes the source files and fixes issues found during testing.', icon: Code2, color: 'bg-mint-tint text-mint-text' },
  { name: 'QA', description: 'Writes and runs tests against the acceptance criteria.', icon: ClipboardCheck, color: 'bg-peach-tint text-peach-text' },
  { name: 'Reviewer', description: 'Reviews the results and reports risks and remaining issues.', icon: ShieldCheck, color: 'bg-pink-tint text-pink-text' },
]

export default function Onboarding() {
  const navigate = useNavigate()
  const [step, setStep] = useState(0)
  const [mode, setMode] = useState(() => readPreferences().mode)
  const [error, setError] = useState('')
  function next() {
    if (step < 2) { setStep(step + 1); return }
    if (!savePreferences({ ...readPreferences(), mode })) {
      setError('Could not save preferences. Check your browser storage settings.')
      return
    }
    navigate('/')
  }
  return (
    <div className="-m-10 flex min-h-screen items-center justify-center bg-gradient-to-br from-indigo-tint via-[#F7F0FF] to-lemon-tint p-4 sm:p-10">
      <Card className="grid w-full max-w-[1080px] overflow-hidden p-0 lg:min-h-[630px] lg:grid-cols-[290px_1fr]">
        <aside className="flex flex-col gap-6 bg-gradient-to-br from-indigo to-[#7772F5] p-6 text-white lg:p-8">
          <Link to="/" className="flex items-center gap-3 text-xl font-extrabold"><Logo />AgentForge</Link>
          <div className="hidden lg:block"><p className="text-sm font-bold text-white/80">Workspace setup</p><h2 className="mt-2 text-3xl font-extrabold">Get started</h2></div>
          <ol className="flex gap-3 lg:flex-col" aria-label="Setup steps">
            {steps.map((label, i) => <li key={label} aria-current={i === step ? 'step' : undefined} className={`flex flex-1 items-center gap-3 rounded-xl p-2 lg:flex-none ${i === step ? 'bg-white/20 font-bold' : 'text-white/80'}`}>
              <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full border border-white/60">{i < step ? '✓' : i + 1}</span>
              <span className="sr-only text-sm sm:not-sr-only">{label}</span>
            </li>)}
          </ol>
          <p className="mt-auto hidden text-sm text-white/80 lg:block">Local profile only · Setup stays in this browser.</p>
        </aside>
        <main className="flex min-w-0 flex-col gap-6 p-6 sm:p-10">
          <div><Tag>Step {step + 1} of 3</Tag><h1 className="h1 mt-3">{steps[step]}</h1>
            <p className="mt-2 text-ink-muted">{['Meet the five agents in your delivery workflow.', 'Check the actual connection to your AgentForge backend.', 'Choose the default build mode for this browser.'][step]}</p></div>
          <div className="flex-1">
            {step === 0 && <ul className="grid gap-3 sm:grid-cols-2">{agents.map(({ name, description, icon: Icon, color }) =>
              <li key={name} className="flex gap-3 rounded-2xl border border-line p-4"><span className={`h-fit rounded-xl p-2 ${color}`}><Icon size={20} aria-hidden /></span><div><h2 className="font-extrabold">{name}</h2><p className="help mt-1">{description}</p></div></li>
            )}</ul>}
            {step === 1 && <HealthPanel />}
            {step === 2 && <ModePicker mode={mode} onChange={setMode} />}
          </div>
          {error && <p role="alert" className="text-pink-text">{error}</p>}
          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line pt-5">
            {step > 0 ? <Button variant="secondary" onClick={() => setStep(step - 1)}><ArrowLeft size={16} /> Back</Button> : <Link to="/" className="font-bold text-indigo-text">Skip setup</Link>}
            <Button onClick={next}>{step === 2 ? 'Finish setup' : 'Next'} <ArrowRight size={16} /></Button>
          </div>
          <p className="help lg:hidden">Local profile only · Setup stays in this browser.</p>
        </main>
      </Card>
    </div>
  )
}
