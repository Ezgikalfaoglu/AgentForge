// Owner: Azra. Design: /design/07-delivery-studio.png
import { PageScaffold } from '../components/common/PageScaffold'

export default function DeliveryStudio() {
  return <PageScaffold title="Delivery studio" subtitle="What the team delivered: requirements, design, code, tests and the review." owner="Azra" design="07-delivery-studio.png"
    tasks={['GA-07 tabs: Requirements, Design, Code, Tests, Review from the project API', 'GA-08 code viewer with version switch and diff between fix rounds', 'GA-06 review card with verdict and security notes', 'AF-06 / AF-07 Markdown, JSON and ZIP download buttons (Melike)']} />
}
