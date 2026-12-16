// Shown for an address the app does not have, instead of an empty page. Owner: Nisa (FS-10).
import { Link, useLocation } from 'react-router-dom'
import { Compass } from 'lucide-react'

export default function NotFound() {
  const { pathname } = useLocation()
  return (
    <section className="card mx-auto mt-10 flex max-w-[520px] flex-col items-center gap-3 p-10 text-center">
      <Compass size={44} strokeWidth={1.5} className="text-indigo" aria-hidden />
      <h1 className="h1 text-[28px]">Page not found</h1>
      <p className="text-ink-muted">There is no page at <code className="font-mono text-[14px]">{pathname}</code>.</p>
      <Link to="/" className="btn-primary mt-2">Back to Home</Link>
    </section>
  )
}
