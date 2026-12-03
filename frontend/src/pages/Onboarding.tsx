// Owner: Melike. Design: /design/03-onboarding.png
import { PageScaffold } from '../components/common/PageScaffold'

export default function Onboarding() {
  return <PageScaffold title="Welcome" subtitle="Meet the AI team, check setup, pick defaults." owner="Melike" design="03-onboarding.png"
    tasks={['AF-08 three-step wizard', 'AF-08 setup check from /api/health']} />
}
