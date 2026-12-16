// The one question a page answers, shown above its title with the same icon as in the sidebar.
// Helps a first-time viewer (and the demo audience) see at once why the page exists. Owner: Nisa (FS-10).
import type { LucideIcon } from 'lucide-react'

export function PageQuestion({ icon: Icon, children }: { icon: LucideIcon; children: string }) {
  return (
    <p className="flex items-center gap-2 text-[14px] font-bold text-indigo-text">
      <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-indigo-tint"><Icon size={16} strokeWidth={2.4} aria-hidden /></span>
      {children}
    </p>
  )
}
