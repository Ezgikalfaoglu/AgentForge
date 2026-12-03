// Owner: Melike. Design: /design/11-settings.png
import { PageScaffold } from '../components/common/PageScaffold'

export default function Settings() {
  return <PageScaffold title="Settings" subtitle="Profile, build defaults and connection checks." owner="Melike" design="11-settings.png"
    tasks={['AF-08 profile + defaults (mode) stored locally', 'AF-08 connection check via /api/health', 'AF-08 reduce-motion and status-word toggles']} />
}
