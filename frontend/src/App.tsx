import { Route, Routes } from 'react-router-dom'
import { AppShell } from './components/layout/AppShell'
import Overview from './pages/Overview'
import ResearchWorkspace from './pages/ResearchWorkspace'
import EvidenceAtlas from './pages/EvidenceAtlas'
import ResearchReport from './pages/ResearchReport'
import ResearchLibrary from './pages/ResearchLibrary'
import AgentObservatory from './pages/AgentObservatory'
import BenchmarkLab from './pages/BenchmarkLab'
import Settings from './pages/Settings'
import SignIn from './pages/SignIn'
import SignUp from './pages/SignUp'
import Onboarding from './pages/Onboarding'

export default function App() {
  return (
    <Routes>
      <Route path="/sign-in" element={<div className="p-10"><SignIn /></div>} />
      <Route path="/sign-up" element={<div className="p-10"><SignUp /></div>} />
      <Route path="/welcome" element={<div className="p-10"><Onboarding /></div>} />
      <Route element={<AppShell />}>
        <Route path="/" element={<Overview />} />
        <Route path="/workspace" element={<ResearchWorkspace />} />
        <Route path="/workspace/:id" element={<ResearchWorkspace />} />
        <Route path="/evidence" element={<EvidenceAtlas />} />
        <Route path="/reports" element={<ResearchReport />} />
        <Route path="/reports/:id" element={<ResearchReport />} />
        <Route path="/library" element={<ResearchLibrary />} />
        <Route path="/observatory" element={<AgentObservatory />} />
        <Route path="/benchmark" element={<BenchmarkLab />} />
        <Route path="/settings" element={<Settings />} />
      </Route>
    </Routes>
  )
}
