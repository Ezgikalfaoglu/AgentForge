// Owner: Nisa. Design: /design/06-traceability.png
import { PageScaffold } from '../components/common/PageScaffold'

export default function TraceabilityMap() {
  return <PageScaffold title="Traceability map" subtitle="Every user story, its acceptance criteria, the files that build it and the tests that prove it." owner="Nisa" design="06-traceability.png"
    tasks={['FS-06 story list with status chips (Passed / Failing / Untested / Not run)', 'FS-06 matrix: criterion → files → tests from /traceability', 'FS-06 click a test to see its last result and message', 'RK-06 traceability warnings from the backend (Eda)']} />
}
