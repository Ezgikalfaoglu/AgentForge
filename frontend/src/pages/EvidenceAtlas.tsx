// Owner: Nisa. Design: /design/06-evidence-atlas.png
import { PageScaffold } from '../components/common/PageScaffold'

export default function EvidenceAtlas() {
  return <PageScaffold title="Evidence atlas" subtitle="Pick a claim to see which papers back it and which push against it." owner="Nisa" design="06-evidence-atlas.png"
    tasks={["FS-06 claim list with status chips", "FS-06 map: sources \u2192 evidence \u2192 claims from /claims, /evidence, /sources", "FS-06 source list view with access labels", "RK-08 evidence-network data from /graph"]} />
}
