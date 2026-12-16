import type { InputHTMLAttributes, ReactNode } from 'react'
import { useId } from 'react'
import { Link } from 'react-router-dom'
import { Check, ClipboardList, ShieldCheck, TestTube2, Workflow } from 'lucide-react'
import { Logo } from '../layout/Logo'

const highlights = [
  { title: 'Writes clear stories', detail: 'Your request becomes stories with testable criteria.', icon: ClipboardList, color: 'bg-indigo' },
  { title: 'Designs before coding', detail: 'Files, components and interfaces are planned first.', icon: Workflow, color: 'bg-mint' },
  { title: 'Tests every criterion', detail: 'Real pytest runs show what passed and what failed.', icon: TestTube2, color: 'bg-peach' },
  { title: 'Reviews and delivers', detail: 'Download the code, tests and report as a ZIP.', icon: ShieldCheck, color: 'bg-pink' },
]

export function AuthFrame({ children, signup = false }: { children: ReactNode; signup?: boolean }) {
  return (
    <div className="-m-10 flex min-h-screen flex-col bg-white lg:flex-row">
      <section className={`relative hidden min-w-0 flex-col overflow-hidden bg-gradient-to-br px-10 py-12 lg:flex xl:px-14 ${signup ? 'lg:order-2 lg:w-[43%] from-[#FFF6D6] via-[#FFEFF5] to-indigo-tint' : 'lg:w-[55%] from-indigo-tint via-[#F7F0FF] to-[#FFEFF5]'}`} aria-label="About AgentForge">
        <Link to="/" className="relative flex items-center gap-3 text-xl font-extrabold tracking-tight"><Logo />AgentForge</Link>
        {signup ? (
          <div className="relative my-auto flex flex-col gap-5 py-10">
            <h2 className="text-4xl font-extrabold leading-tight tracking-tight">A software team that<br />shows its work.</h2>
            {highlights.map(({ title, detail, icon: Icon, color }, i) => (
              <div key={title} className={`card flex items-center gap-4 p-4 ${i % 2 ? 'ml-5' : ''}`}>
                <span className={`rounded-btn p-3 text-white ${color}`}><Icon size={22} aria-hidden /></span>
                <div><h3 className="font-extrabold">{title}</h3><p className="help">{detail}</p></div>
              </div>
            ))}
          </div>
        ) : (
          <>
            <div className="relative mt-12 flex flex-col gap-4">
              <h1 className="text-[46px] font-extrabold leading-[1.06] tracking-[-0.04em]">Every request grows<br />into tested code.</h1>
              <p className="max-w-[460px] text-[17px] leading-relaxed text-ink-muted">Five AI agents plan, design, code, test and review, so every user story is backed by a test that really ran.</p>
            </div>
            <div className="relative my-auto flex min-h-[300px] items-center justify-center py-6">
              <svg className="w-full max-w-[520px]" viewBox="0 0 520 410" aria-hidden="true">
                <g fill="none" stroke="#5B5BFF" strokeWidth="5" strokeLinecap="round">
                  <path d="M260 352V182 M260 300Q240 250 120 200 M260 300Q280 250 400 200" />
                  <path d="M120 200Q110 145 62 104 M120 200Q145 140 168 88 M260 182Q230 120 214 60 M260 182Q290 120 308 60 M400 200Q380 140 352 88 M400 200Q440 150 458 104" strokeWidth="3" />
                </g>
                {[[62,104,'#2DD4A4'],[168,88,'#B9F2DF'],[214,60,'#FFD23F'],[308,60,'#FFE9A3'],[352,88,'#FFC9B3'],[458,104,'#FF5C9A']].map(([x,y,color]) => <circle key={String(x)} cx={x} cy={y} r="23" fill={String(color)} />)}
                <rect x="150" y="352" width="220" height="54" rx="20" fill="#5B5BFF" />
                <text x="260" y="386" textAnchor="middle" fill="white" fontSize="17" fontWeight="800">Your request</text>
              </svg>
              <div className="card absolute left-0 top-8 flex items-center gap-2 px-3 py-2 text-sm font-bold"><ClipboardList size={18} className="text-mint-text" />Wrote 3 code files</div>
              <div className="card absolute bottom-4 right-0 flex items-center gap-2 px-3 py-2 text-sm font-bold"><Check size={18} className="text-mint-text" />Tests passed</div>
            </div>
          </>
        )}
      </section>
      <main className={`flex min-w-0 flex-1 flex-col px-6 py-8 sm:px-12 lg:justify-center ${signup ? 'lg:order-1' : ''}`}>
        <div className="mb-8 flex items-center justify-between lg:hidden"><Link to="/" className="flex items-center gap-3 text-xl font-extrabold"><Logo />AgentForge</Link></div>
        <div className="mx-auto flex w-full max-w-[440px] flex-col gap-6">{children}</div>
      </main>
    </div>
  )
}

interface FieldProps extends InputHTMLAttributes<HTMLInputElement> {
  label: string
  error?: string
  trailing?: ReactNode
}

export function AuthField({ label, error, trailing, ...props }: FieldProps) {
  const id = useId()
  return (
    <div className="flex flex-col gap-2">
      <label htmlFor={id} className="text-sm font-bold">{label}</label>
      <div className="relative">
        <input {...props} id={id} className={`field ${trailing ? 'pr-20' : ''}`} aria-invalid={!!error} aria-describedby={error ? `${id}-error` : undefined} />
        {trailing && <div className="absolute right-2 top-2">{trailing}</div>}
      </div>
      {error && <span id={`${id}-error`} className="text-sm font-semibold text-pink-text">{error}</span>}
    </div>
  )
}

export function LocalOnly() {
  return <p className="help text-center">Local profile only · No authentication service or password storage.</p>
}
