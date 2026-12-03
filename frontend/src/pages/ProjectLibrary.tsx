// Owner: Melike. Design: /design/08-library.png
import { PageScaffold } from '../components/common/PageScaffold'

export default function ProjectLibrary() {
  return <PageScaffold title="Your projects" subtitle="Every request the team built, with its code, tests and review." owner="Melike" design="08-library.png"
    tasks={['AF-02 search + filter tabs from /projects/history', 'AF-03 favorite + rename', 'AF-04 delete with undo', 'AF-05 cards, empty / loading / error states']} />
}
