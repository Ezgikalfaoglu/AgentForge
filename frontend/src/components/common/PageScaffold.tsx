// Placeholder used until the owner builds the real page. Shows the target design and the open tasks.
import type { ReactNode } from 'react'

interface Props { title: string; subtitle: string; owner: string; design: string; tasks: string[]; children?: ReactNode }

export function PageScaffold({ title, subtitle, owner, design, tasks, children }: Props) {
  return (
    <section className="flex flex-col gap-6">
      <header><h1 className="h1">{title}</h1><p className="mt-1 text-ink-muted">{subtitle}</p></header>
      {children}
      <div className="card grid gap-6 p-6 lg:grid-cols-[1fr_360px]">
        <img src={`/design/${design}`} alt={`Target design: ${title}`} className="w-full rounded-2xl border border-line" />
        <div className="flex flex-col gap-3">
          <span className="tag self-start bg-lemon-tint text-lemon-text">Not built yet · owner: {owner}</span>
          <p className="help">The picture is the approved design. Build the page with live API data; never ship this placeholder.</p>
          <ul className="flex flex-col gap-2 text-sm">{tasks.map((t) => <li key={t} className="rounded-xl bg-mist px-3 py-2">☐ {t}</li>)}</ul>
        </div>
      </div>
    </section>
  )
}
