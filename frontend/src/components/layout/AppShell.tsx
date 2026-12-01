import { Outlet } from 'react-router-dom'
import { Sidebar } from './Sidebar'
import { ModeBadge } from '../common/ModeBadge'

export function AppShell() {
  return (
    <div className="flex min-h-screen">
      <Sidebar />
      <main className="flex min-w-0 flex-1 flex-col gap-6 px-10 py-7">
        <div className="flex justify-end"><ModeBadge /></div>
        <Outlet />
      </main>
    </div>
  )
}
