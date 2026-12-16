import { Route, Routes } from 'react-router-dom'
import { AppShell } from './components/layout/AppShell'
import Overview from './pages/Overview'
import ProjectWorkspace from './pages/ProjectWorkspace'
import TraceabilityMap from './pages/TraceabilityMap'
import DeliveryStudio from './pages/DeliveryStudio'
import ProjectLibrary from './pages/ProjectLibrary'
import AgentObservatory from './pages/AgentObservatory'
import BenchmarkLab from './pages/BenchmarkLab'
import Settings from './pages/Settings'
import SignIn from './pages/SignIn'
import SignUp from './pages/SignUp'
import Onboarding from './pages/Onboarding'
import NotFound from './pages/NotFound'

export default function App() {
  return (
    <Routes>
      <Route path="/sign-in" element={<div className="p-10"><SignIn /></div>} />
      <Route path="/sign-up" element={<div className="p-10"><SignUp /></div>} />
      <Route path="/welcome" element={<div className="p-10"><Onboarding /></div>} />
      <Route element={<AppShell />}>
        <Route path="/" element={<Overview />} />
        <Route path="/workspace" element={<ProjectWorkspace />} />
        <Route path="/workspace/:id" element={<ProjectWorkspace />} />
        <Route path="/traceability" element={<TraceabilityMap />} />
        <Route path="/traceability/:id" element={<TraceabilityMap />} />
        <Route path="/delivery" element={<DeliveryStudio />} />
        <Route path="/delivery/:id" element={<DeliveryStudio />} />
        <Route path="/library" element={<ProjectLibrary />} />
        <Route path="/observatory" element={<AgentObservatory />} />
        <Route path="/observatory/:id" element={<AgentObservatory />} />
        <Route path="/benchmark" element={<BenchmarkLab />} />
        <Route path="/settings" element={<Settings />} />
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  )
}
