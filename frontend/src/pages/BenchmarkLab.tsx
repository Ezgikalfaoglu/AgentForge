// Owner: Nisa. Design: /design/10-benchmark-lab.png
import { PageScaffold } from '../components/common/PageScaffold'

export default function BenchmarkLab() {
  return <PageScaffold title="Benchmark lab" subtitle="Single agent vs. the AgentForge team, same requests, model and budget." owner="Nisa" design="10-benchmark-lab.png"
    tasks={['FS-08 setup + request set from /benchmark/requests', 'FS-08 metric cards; show ’not measured’ until real results', 'FS-08 Recharts comparison from /benchmark/{id}/results', 'CA-10 runner + RK-09 metrics (backend)']} />
}
