// Owner: Nisa (FS-01). Matches docs/design screens 04-11.
import { NavLink, Link } from 'react-router-dom'
import { BarChart3, Eye, Home, Library, ListChecks, Menu, Package, Plus, Settings, Sprout } from 'lucide-react'
import { Logo } from './Logo'

const main = [
  { to: '/', label: 'Home', icon: Home },
  { to: '/workspace', label: 'Workspace', icon: Sprout },
  { to: '/traceability', label: 'Traceability', icon: ListChecks },
  { to: '/delivery', label: 'Delivery', icon: Package },
  { to: '/library', label: 'Projects', icon: Library },
]
const insights = [
  { to: '/observatory', label: 'Agent observatory', icon: Eye },
  { to: '/benchmark', label: 'Benchmark lab', icon: BarChart3 },
]

function Item({ to, label, icon: Icon }: { to: string; label: string; icon: typeof Home }) {
  return (
    <NavLink to={to} end={to === '/'} className={({ isActive }) =>
      `flex items-center gap-3 rounded-[14px] px-3 py-2.5 text-[14.5px] font-semibold ${isActive ? 'bg-indigo-tint text-indigo-text' : 'text-ink-muted hover:bg-mist hover:text-ink'}`}>
      <Icon size={20} strokeWidth={1.8} />{label}
    </NavLink>
  )
}

function Navigation() {
  return (
    <>
      <Link to="/" className="flex items-center gap-3 px-1.5 pb-5 text-[19px] font-extrabold tracking-tight"><Logo />AgentForge</Link>
      <Link to="/" className="btn-primary mb-4 w-full"><Plus size={18} strokeWidth={2.4} />New project</Link>
      {main.map((i) => <Item key={i.to} {...i} />)}
      <div className="px-3 pb-1.5 pt-4 text-xs font-bold text-ink-soft">Insights</div>
      {insights.map((i) => <Item key={i.to} {...i} />)}
      <div className="flex-1" />
      <Item to="/settings" label="Settings" icon={Settings} />
    </>
  )
}

export function Sidebar() {
  return <>
    <nav aria-label="Main" className="hidden w-[252px] shrink-0 flex-col gap-1 border-r border-[#E6E8F5] bg-white px-4 py-5 md:flex">
      <Navigation />
    </nav>
    <details className="border-b border-line bg-white md:hidden">
      <summary className="flex cursor-pointer items-center justify-between px-4 py-3 font-extrabold">
        <span className="flex items-center gap-2"><Logo />AgentForge</span>
        <span className="flex items-center gap-2 text-sm"><Menu size={20} aria-hidden />Menu</span>
      </summary>
      <nav aria-label="Main" className="flex flex-col gap-1 px-4 pb-4"
        onClick={(event) => {
          if ((event.target as Element).closest('a')) event.currentTarget.closest('details')?.removeAttribute('open')
        }}>
        <Navigation />
      </nav>
    </details>
  </>
}
