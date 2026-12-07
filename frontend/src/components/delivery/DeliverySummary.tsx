
import { Card } from '../common/Card'
import type { ProjectSummary } from '../../services/api'
import type {
    Review,
    StoryTrace,
    TestRun,
} from '../../types/project'

interface Props {
    project: ProjectSummary
    runs: TestRun[] | null
    traceability: StoryTrace[] | null
    review: Review | null
}

interface MetricProps {
    label: string
    value: string | number
    detail: string
    tone?: 'default' | 'success' | 'warning'
    compact?: boolean
}

function MetricCard({
    label,
    value,
    detail,
    tone = 'default',
    compact = false,
}: MetricProps) {

    const colors = {
        default: 'text-ink',
        success: 'text-mint-text',
        warning: 'text-peach-text',
    }

    return (
        <Card className="min-w-0 p-5">
            <p className="text-[13px] font-bold text-ink-muted">
                {label}
            </p>

            <p
                className={`mt-2 font-extrabold ${compact
                        ? 'text-[16px] leading-snug'
                        : 'break-words text-[25px]'
                    } ${colors[tone]}`}
            >
                {value}
            </p>

            <p className="mt-1 text-[12px] leading-relaxed text-ink-soft">
                {detail}
            </p>
        </Card>
    )
}

function totalTests(run: TestRun) {
    return run.passed + run.failed + run.errors
}

export function DeliverySummary({
    project,
    runs,
    traceability,
    review,
}: Props) {

    const stories = project.requirements?.stories ?? []

    const criterionIds = stories.flatMap(
        story => story.acceptance_criteria.map(
            criterion => criterion.id
        )
    )

    const passedIds = new Set(
        (traceability ?? [])
            .flatMap(story => story.criteria)
            .filter(criterion => criterion.status === 'passed')
            .map(criterion => criterion.criterion_id)
    )

    const passedCriteria = criterionIds.filter(
        id => passedIds.has(id)
    ).length

    const lastRun = runs && runs.length > 0
        ? runs[runs.length - 1]
        : undefined
    const firstRun = runs?.[0]

    const allCriteriaPassed =
        traceability !== null &&
        criterionIds.length > 0 &&
        passedCriteria === criterionIds.length

    return (
        <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">

            <MetricCard
                label="Stories"
                value={project.requirements ? stories.length : '—'}
                detail={`${criterionIds.length} acceptance criteria`}
            />

            <MetricCard
                label="Criteria passed"
                value={
                    traceability !== null && project.requirements
                        ? `${passedCriteria} / ${criterionIds.length}`
                        : '—'
                }
                detail={
                    lastRun
                        ? `Latest run: ${lastRun.id}`
                        : 'No recorded test run'
                }
                tone={allCriteriaPassed ? 'success' : 'default'}
            />

            <MetricCard
                label="Tests"
                value={
                    lastRun
                        ? `${lastRun.passed} / ${totalTests(lastRun)}`
                        : '—'
                }
                detail={
                    firstRun
                        ? `${firstRun.id} was ${firstRun.passed} / ${totalTests(firstRun)}`
                        : 'No recorded test run'
                }
                tone={
                    lastRun
                        ? lastRun.ok ? 'success' : 'warning'
                        : 'default'
                }
            />

            <MetricCard
                label="Fix rounds"
                value={project.fix_rounds}
                detail={
                    project.session.request.mode === 'quick'
                        ? 'Quick mode'
                        : 'Deep mode'
                }
            />

            <MetricCard
                label="Review"
                compact
                value={
                    review
                        ? review.verdict === 'approve'
                            ? 'Approved'
                            : 'Changes requested'
                        : 'Pending'
                }
                detail={
                    review
                        ? `${review.security_notes.length} security notes`
                        : 'No recorded verdict'
                }
                tone={
                    review
                        ? review.verdict === 'approve'
                            ? 'success'
                            : 'warning'
                        : 'default'
                }
            />

            <MetricCard
                label="Tokens"
                value={project.session.tokens_used.toLocaleString('en-US')}
                detail="Recorded token usage"
            />

        </div>
    )
}
