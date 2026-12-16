import { Outlet } from 'react-router-dom'
import { Sidebar } from './Sidebar'
import { ModeBadge } from '../common/ModeBadge'

export function AppShell() {
  return (
    <div className="flex min-h-screen flex-col md:flex-row">
      <Sidebar />
      <main className="flex min-w-0 flex-1 flex-col gap-6 px-4 py-5 sm:px-6 md:px-10 md:py-7">
        <div className="flex justify-end"><ModeBadge /></div>
        <Outlet />
      </main>
    </div>
  )
}
