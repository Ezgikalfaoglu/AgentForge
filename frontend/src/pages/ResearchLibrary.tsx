// Owner: Melike. Design: /design/08-library.png
import { PageScaffold } from '../components/common/PageScaffold'

export default function ResearchLibrary() {
  return <PageScaffold title="Your library" subtitle="Every question you've asked, with its canopy, sources and report." owner="Melike" design="08-library.png"
    tasks={["AF-02 search + filter tabs from /research/history", "AF-03 favorite + rename", "AF-04 delete with undo", "AF-05 cards, empty / loading / error states"]} />
}
