
import { VersionedCodeViewer } from './VersionedCodeViewer'

import {
    CheckCircle2,
    FileCode2,
    ShieldAlert,
    Clock,
} from 'lucide-react'

import { Tag } from '../common/Tag'
import { StatusChip } from '../common/StatusChip'

import type {
    CodeBundle,
    Design,
    Requirements,
    Review,
    SourceFile,
    StoryTrace,
    TestBundle,
    TestRun,
} from '../../types/project'


function EmptyState({ message }: { message: string }) {
    return (
        <div className="flex flex-col items-center justify-center gap-3 rounded-2xl bg-mist p-12 text-center">
            <Clock size={28} className="text-ink-soft" />
            <p className="text-sm text-ink-muted">
                {message}
            </p>
        </div>
    )
}


function SectionTitle({ title }: { title: string }) {
    return (
        <h2 className="text-xl font-extrabold text-ink">
            {title}
        </h2>
    )
}


// ----------------------------------------------------------------
// Requirements
// ----------------------------------------------------------------

interface RequirementsProps {
    requirements: Requirements | null
    traceability: StoryTrace[] | null
}

export function RequirementsTab({
    requirements,
    traceability,
}: RequirementsProps) {

    if (!requirements) {
        return (
            <EmptyState message="Requirements have not been generated yet." />
        )
    }

    const traceMap = new Map(
        (traceability ?? [])
            .flatMap(story => story.criteria)
            .map(criterion => [
                criterion.criterion_id,
                criterion.status,
            ] as const)
    )

    return (
        <div className="space-y-6">

            <div>
                <SectionTitle title="Requirements" />

                <p className="mt-2 text-sm leading-relaxed text-ink-muted">
                    {requirements.summary}
                </p>
            </div>

            {requirements.assumptions.length > 0 && (
                <div className="rounded-2xl bg-indigo-tint p-4">

                    <h3 className="font-bold text-indigo-text">
                        Assumptions
                    </h3>

                    <ul className="mt-3 list-disc space-y-2 pl-5 text-sm text-ink">
                        {requirements.assumptions.map((assumption, index) => (
                            <li key={index}>
                                {assumption}
                            </li>
                        ))}
                    </ul>

                </div>
            )}

            <div className="space-y-4">

                {requirements.stories.map(story => (
                    <article
                        key={story.id}
                        className="rounded-2xl border border-line p-5"
                    >

                        <div className="flex flex-wrap items-start gap-3">

                            <Tag tone="indigo">
                                {story.id}
                            </Tag>

                            <h3 className="flex-1 text-sm font-bold leading-relaxed">
                                {story.story}
                            </h3>

                        </div>

                        <div className="mt-5 space-y-3">

                            <p className="text-xs font-bold uppercase tracking-wide text-ink-muted">
                                Acceptance criteria
                            </p>

                            {story.acceptance_criteria.map(criterion => (

                                <div
                                    key={criterion.id}
                                    className="flex flex-wrap items-start gap-3 rounded-xl bg-mist p-3"
                                >

                                    <span className="font-mono text-xs font-bold text-indigo-text">
                                        {criterion.id}
                                    </span>

                                    <span className="min-w-[120px] flex-1 text-sm leading-relaxed">
                                        {criterion.text}
                                    </span>

                                    {traceMap.has(criterion.id) ? (
                                        <StatusChip
                                            status={traceMap.get(criterion.id)!}
                                        />
                                    ) : (
                                        <Tag tone="gray">
                                            Status unavailable
                                        </Tag>
                                    )}

                                </div>

                            ))}

                        </div>

                    </article>
                ))}

            </div>

        </div>
    )
}


// ----------------------------------------------------------------
// Design
// ----------------------------------------------------------------

export function DesignTab({
    design,
}: {
    design: Design | null
}) {

    if (!design) {
        return (
            <EmptyState message="The architecture has not been generated yet." />
        )
    }

    return (
        <div className="space-y-6">

            <SectionTitle title="System design" />

            <section>

                <h3 className="mb-3 font-bold">
                    Components
                </h3>

                <div className="grid gap-3 sm:grid-cols-2">

                    {design.components.map((component, index) => (
                        <div
                            key={index}
                            className="rounded-xl bg-indigo-tint p-4 text-sm font-medium text-indigo-text"
                        >
                            {component}
                        </div>
                    ))}

                </div>

            </section>

            <section>

                <h3 className="mb-3 font-bold">
                    Planned files
                </h3>

                <div className="overflow-x-auto rounded-xl border border-line">

                    <table className="w-full text-left text-sm">

                        <thead className="bg-mist text-ink-muted">
                            <tr>
                                <th className="p-3">File</th>
                                <th className="p-3">Purpose</th>
                                <th className="p-3">Stories</th>
                            </tr>
                        </thead>

                        <tbody>

                            {design.files.map(file => (
                                <tr
                                    key={file.path}
                                    className="border-t border-line"
                                >

                                    <td className="p-3 font-mono text-xs font-bold text-indigo-text">
                                        {file.path}
                                    </td>

                                    <td className="p-3">
                                        {file.purpose}
                                    </td>

                                    <td className="p-3">

                                        <div className="flex flex-wrap gap-1">

                                            {file.stories.length > 0
                                                ? file.stories.map(id => (
                                                    <Tag key={id}>{id}</Tag>
                                                ))
                                                : '—'}

                                        </div>

                                    </td>

                                </tr>
                            ))}

                        </tbody>

                    </table>

                </div>

            </section>

            <section>

                <h3 className="mb-3 font-bold">
                    Interfaces
                </h3>

                <div className="space-y-2">

                    {design.interfaces.map((item, index) => (
                        <div
                            key={index}
                            className="whitespace-pre-wrap break-words rounded-xl bg-mist p-3 font-mono text-xs"
                        >
                            {item}
                        </div>
                    ))}

                </div>

            </section>

            {design.notes && (
                <section className="rounded-xl bg-lemon-tint p-4">

                    <h3 className="font-bold text-lemon-text">
                        Design notes
                    </h3>

                    <p className="mt-2 text-sm leading-relaxed">
                        {design.notes}
                    </p>

                </section>
            )}

        </div>
    )
}


// ----------------------------------------------------------------
// Code
// ----------------------------------------------------------------



interface CodeProps {
    projectId: string
    code: CodeBundle | null
    versions: number | null
}

export function CodeTab({
    projectId,
    code,
    versions,
}: CodeProps) {

    return (
        <VersionedCodeViewer
            projectId={projectId}
            latestCode={code}
            versions={versions}
        />
    )
}



function SourceViewer({
    file,
}: {
    file: SourceFile
}) {

    const lines = file.content.split('\n')

    return (
        <div className="max-h-[620px] overflow-auto rounded-2xl bg-ink py-4 text-white">

            <pre className="min-w-max font-mono text-[12px] leading-7">

                {lines.map((line, index) => (

                    <div
                        key={index}
                        className="flex pr-5 hover:bg-white/5"
                    >

                        <span
                            aria-hidden="true"
                            className="inline-block w-12 shrink-0 select-none pr-4 text-right text-ink-soft"
                        >
                            {index + 1}
                        </span>

                        <code className="whitespace-pre text-[#E1E4F3]">
                            {line || ' '}
                        </code>

                    </div>

                ))}

            </pre>

        </div>
    )
}


// ----------------------------------------------------------------
// Tests
// ----------------------------------------------------------------

interface TestsProps {
    runs: TestRun[] | null
    tests: TestBundle | null
    fixRounds: number
    stopReason: string | null
}

export function TestsTab({
    runs,
    tests,
    fixRounds,
    stopReason,
}: TestsProps) {

    return (
        <div className="space-y-6">

            <div className="flex flex-wrap items-center justify-between gap-2">

                <SectionTitle title="Test results" />

                <Tag tone="indigo">
                    {fixRounds} fix round(s)
                </Tag>

            </div>

            {(!runs || runs.length === 0) && (
                <EmptyState message="No test execution has been recorded." />
            )}

            {(runs ?? []).map(run => {

                const total =
                    run.passed + run.failed + run.errors

                const rate =
                    total > 0
                        ? Math.round(run.passed / total * 100)
                        : 0

                return (
                    <article
                        key={run.id}
                        className="space-y-4 rounded-2xl border border-line p-5"
                    >

                        <div className="flex flex-wrap items-center justify-between gap-2">

                            <div>

                                <h3 className="font-extrabold">
                                    {run.id} · {
                                        run.round === 0
                                            ? 'Initial run'
                                            : `Fix round ${run.round}`
                                    }
                                </h3>

                                <p className="mt-1 text-xs text-ink-muted">
                                    {run.passed} / {total} passed
                                </p>

                            </div>

                            <Tag tone={run.ok ? 'mint' : 'peach'}>
                                {run.ok ? 'Passed' : 'Unsuccessful'}
                            </Tag>

                        </div>

                        <div className="h-3 overflow-hidden rounded-full bg-mist">

                            <div
                                className="h-full rounded-full bg-mint transition-all"
                                style={{ width: `${rate}%` }}
                            />

                        </div>

                        <div className="grid grid-cols-3 gap-2">

                            <div className="rounded-xl bg-mint-tint p-3">

                                <p className="text-xs text-mint-text">
                                    Passed
                                </p>

                                <p className="text-xl font-extrabold text-mint-text">
                                    {run.passed}
                                </p>

                            </div>

                            <div className="rounded-xl bg-peach-tint p-3">

                                <p className="text-xs text-peach-text">
                                    Failed
                                </p>

                                <p className="text-xl font-extrabold text-peach-text">
                                    {run.failed}
                                </p>

                            </div>

                            <div className="rounded-xl bg-pink-tint p-3">

                                <p className="text-xs text-pink-text">
                                    Errors
                                </p>

                                <p className="text-xl font-extrabold text-pink-text">
                                    {run.errors}
                                </p>

                            </div>

                        </div>

                        <div className="space-y-2">

                            {run.results.map((result, index) => (

                                <div
                                    key={`${result.name}-${index}`}
                                    className="rounded-xl bg-mist p-3"
                                >

                                    <div className="flex flex-wrap items-center justify-between gap-2">

                                        <span className="break-all font-mono text-xs">
                                            {result.name}
                                        </span>

                                        <Tag tone={
                                            result.outcome === 'passed'
                                                ? 'mint'
                                                : result.outcome === 'skipped'
                                                    ? 'gray'
                                                    : 'peach'
                                        }>
                                            {result.outcome}
                                        </Tag>

                                    </div>

                                    {result.message && (
                                        <p className="mt-2 whitespace-pre-wrap break-words text-xs text-ink-muted">
                                            {result.message}
                                        </p>
                                    )}

                                </div>

                            ))}

                        </div>

                        {run.output && (

                            <details className="rounded-xl bg-mist p-3">

                                <summary className="cursor-pointer text-sm font-bold">
                                    Test output
                                </summary>

                                <pre className="mt-3 max-h-64 overflow-auto whitespace-pre-wrap break-words font-mono text-xs">
                                    {run.output}
                                </pre>

                            </details>

                        )}

                    </article>
                )
            })}

            {stopReason && (
                <div className="rounded-xl bg-lemon-tint p-4 text-sm text-lemon-text">
                    <b>Stop reason:</b> {stopReason}
                </div>
            )}

            {tests && (
                <section className="space-y-3">

                    <h3 className="font-bold">
                        Generated test files
                    </h3>

                    {tests.files.map(file => (
                        <details
                            key={file.path}
                            className="rounded-xl border border-line p-4"
                        >

                            <summary className="cursor-pointer font-mono text-sm font-bold">

                                <FileCode2
                                    size={16}
                                    className="mr-2 inline text-indigo-text"
                                />

                                {file.path}

                            </summary>

                            <div className="mt-3">
                                <SourceViewer file={file} />
                            </div>

                        </details>
                    ))}

                </section>
            )}

        </div>
    )
}


// ----------------------------------------------------------------
// Review
// ----------------------------------------------------------------

export function ReviewTab({
    review,
}: {
    review: Review | null
}) {

    if (!review) {
        return (
            <EmptyState message="No reviewer verdict is available yet." />
        )
    }

    const approved = review.verdict === 'approve'

    return (
        <div className="space-y-6">

            <SectionTitle title="Code review" />

            <div className={
                `flex items-center gap-4 rounded-2xl p-5 ${approved
                    ? 'bg-mint-tint text-mint-text'
                    : 'bg-peach-tint text-peach-text'
                }`
            }>

                {approved
                    ? <CheckCircle2 size={32} />
                    : <ShieldAlert size={32} />}

                <div>

                    <h3 className="text-xl font-extrabold">
                        {approved ? 'Approved' : 'Changes requested'}
                    </h3>

                    <p className="mt-1 text-sm">
                        Final reviewer verdict
                    </p>

                </div>

            </div>

            <section>

                <h3 className="mb-3 font-bold">
                    Reviewer comments
                </h3>

                <div className="space-y-3">

                    {review.comments.map((comment, index) => (
                        <div
                            key={index}
                            className="flex items-start gap-3 rounded-xl border border-line p-4"
                        >

                            <div className="shrink-0">
                                <Tag tone="indigo">
                                    {index + 1}
                                </Tag>
                            </div>

                            <p className="text-sm leading-relaxed">
                                {comment}
                            </p>

                        </div>
                    ))}

                </div>

            </section>

            <section>

                <h3 className="mb-3 font-bold">
                    Security notes
                </h3>

                {review.security_notes.length > 0 ? (

                    <div className="space-y-2">

                        {review.security_notes.map((note, index) => (

                            <div
                                key={index}
                                className="flex items-start gap-3 rounded-xl bg-peach-tint p-4 text-peach-text"
                            >

                                <ShieldAlert
                                    size={18}
                                    className="shrink-0"
                                />

                                <p className="text-sm">
                                    {note}
                                </p>

                            </div>

                        ))}

                    </div>

                ) : (

                    <div className="rounded-xl bg-mist p-4 text-sm text-ink-muted">
                        No security findings were reported by the reviewer.
                        This does not guarantee that the code is secure.
                    </div>

                )}

            </section>

        </div>
    )
}
