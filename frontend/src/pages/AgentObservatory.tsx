// Owner: Nisa. Design: /design/09-observatory.png
import { PageScaffold } from '../components/common/PageScaffold'

export default function AgentObservatory() {
  return <PageScaffold title="Agent observatory" subtitle="What each agent received, returned and cost." owner="Nisa" design="09-observatory.png"
    tasks={['FS-07 calls list from executions', 'FS-07 run timeline from agent_started / agent_finished', 'FS-07 input / output JSON viewer', 'CA-08 stored agent inputs and outputs (Berfin)']} />
}
