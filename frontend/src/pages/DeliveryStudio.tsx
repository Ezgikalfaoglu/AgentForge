
// Owner: Azra.
// Tasks: GA-07, GA-08
// Design: /design/07-delivery-studio.png

import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'

import {
  AlertCircle,
  Loader2,
  PackageCheck,
  RefreshCw,
} from 'lucide-react'

import { api } from '../services/api'

import { Card } from '../components/common/Card'
import { Button } from '../components/common/Button'
import { Tag } from '../components/common/Tag'
import { ExportMenu } from '../components/ExportMenu'

import {
  DeliverySummary,
} from '../components/delivery/DeliverySummary'

import {
  RequirementsTab,
  DesignTab,
  CodeTab,
  TestsTab,
  ReviewTab,
} from '../components/delivery/DeliveryTabs'
import { AppTab } from '../components/delivery/AppTab'

import type {
  ProjectSummary,
} from '../services/api'

import type {
  Review,
  StoryTrace,
} from '../types/project'


type TabName =
  | 'Requirements'
  | 'Design'
  | 'Code'
  | 'Tests'
  | 'Review'
  | 'App'

type CodeResponse =
  Awaited<ReturnType<typeof api.code>>

type TestsResponse =
  Awaited<ReturnType<typeof api.tests>>

type HistoryResponse =
  Awaited<ReturnType<typeof api.history>>


interface DeliveryData {
  project: ProjectSummary
  code: CodeResponse | null
  tests: TestsResponse | null
  traceability: StoryTrace[] | null
  review: Review | null
  unavailable: string[]
}


const tabs: TabName[] = [
  'Requirements',
  'Design',
  'Code',
  'Tests',
  'Review',
  'App',
]


// Load all delivery data through the existing API service.

async function loadDelivery(
  id: string
): Promise<DeliveryData> {

  const project = await api.project(id)

  const [code, tests, traceability, review] =
    await Promise.allSettled([
      api.code(id),
      api.tests(id),
      api.traceability(id),
      api.review(id),
    ])

  const unavailable: string[] = []

  if (code.status === 'rejected') {
    unavailable.push('Code')
  }

  if (tests.status === 'rejected') {
    unavailable.push('Tests')
  }

  if (traceability.status === 'rejected') {
    unavailable.push('Traceability')
  }

  if (review.status === 'rejected') {
    unavailable.push('Review')
  }

  return {
    project,

    code:
      code.status === 'fulfilled'
        ? code.value
        : null,

    tests:
      tests.status === 'fulfilled'
        ? tests.value
        : null,

    traceability:
      traceability.status === 'fulfilled'
        ? traceability.value
        : null,

    review:
      review.status === 'fulfilled'
        ? review.value
        : null,

    unavailable,
  }
}


// ----------------------------------------------------------------
// Delivery route without a project ID
// ----------------------------------------------------------------

function ProjectSelection() {

  const [projects, setProjects] =
    useState<HistoryResponse>([])

  const [loading, setLoading] =
    useState(true)

  const [error, setError] =
    useState<string | null>(null)

  useEffect(() => {

    let active = true

    api.history()
      .then(result => {
        if (active) {
          setProjects(result)
        }
      })
      .catch(error => {
        if (active) {
          setError(
            error instanceof Error
              ? error.message
              : 'Could not load projects.'
          )
        }
      })
      .finally(() => {
        if (active) {
          setLoading(false)
        }
      })

    return () => {
      active = false
    }

  }, [])

  return (
    <section className="space-y-6">

      <div>

        <h1 className="h1">
          Delivery studio
        </h1>

        <p className="mt-2 text-sm text-ink-muted">
          Select a project to inspect the team's delivery.
        </p>

      </div>

      <Card className="space-y-4 p-6">

        {loading && (
          <p className="text-sm text-ink-muted">
            Loading projects…
          </p>
        )}

        {error && (
          <p role="alert" className="text-sm text-peach-text">
            {error}
          </p>
        )}

        {!loading && !error && projects.length === 0 && (

          <div className="py-8 text-center">

            <PackageCheck
              size={36}
              className="mx-auto text-ink-soft"
            />

            <p className="mt-4 font-bold">
              No projects available
            </p>

            <p className="mt-2 text-sm text-ink-muted">
              Start a project to generate a delivery.
            </p>

          </div>

        )}

        {projects.map(project => (

          <Link
            key={project.id}
            to={`/delivery/${project.id}`}
            className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-line p-4 transition hover:border-indigo"
          >

            <div>

              <h3 className="font-bold">
                {project.title}
              </h3>

              <p className="mt-1 text-xs text-ink-muted">
                {project.run_label === 'offline_demo'
                  ? 'Offline demo'
                  : 'Live run'}
              </p>

            </div>

            <Tag tone={
              project.status === 'completed'
                ? 'mint'
                : 'gray'
            }>
              {project.status}
            </Tag>

          </Link>

        ))}

      </Card>

    </section>
  )
}


// ----------------------------------------------------------------
// Delivery for a specific project
// ----------------------------------------------------------------

function ProjectDelivery({
  id,
}: {
  id: string
}) {

  const [data, setData] =
    useState<DeliveryData | null>(null)

  const [loading, setLoading] =
    useState(true)

  const [error, setError] =
    useState<string | null>(null)

  const [refresh, setRefresh] =
    useState(0)

  const [activeTab, setActiveTab] =
    useState<TabName>('Code')


  useEffect(() => {

    let active = true

    setLoading(true)
    setError(null)

    loadDelivery(id)
      .then(result => {
        if (active) {
          setData(result)
        }
      })
      .catch(error => {
        if (active) {

          setData(null)

          setError(
            error instanceof Error
              ? error.message
              : 'Could not load project delivery.'
          )
        }
      })
      .finally(() => {
        if (active) {
          setLoading(false)
        }
      })

    return () => {
      active = false
    }

  }, [id, refresh])


  if (loading) {
    return (
      <Card className="flex min-h-64 items-center justify-center gap-3 p-8">

        <Loader2
          size={24}
          className="animate-spin text-indigo"
        />

        <p className="text-sm text-ink-muted">
          Loading project delivery…
        </p>

      </Card>
    )
  }


  if (error || !data) {
    return (
      <Card className="space-y-4 p-8">

        <AlertCircle
          size={28}
          className="text-peach-text"
        />

        <h2 className="text-xl font-extrabold">
          Delivery unavailable
        </h2>

        <p role="alert" className="text-sm text-ink-muted">
          {error ?? 'No delivery data was returned.'}
        </p>

        <div className="flex flex-wrap gap-3">

          <Button
            onClick={() => setRefresh(value => value + 1)}
          >
            Try again
          </Button>

          <Link
            className="btn-secondary"
            to="/delivery"
          >
            Select another project
          </Link>

        </div>

      </Card>
    )
  }


  const {
    project,
    code,
    tests,
    traceability,
    review,
    unavailable,
  } = data

  const session = project.session

  const runs = tests?.runs ?? null
  const lastRun = runs && runs.length > 0
    ? runs[runs.length - 1]
    : undefined

  const storyCount =
    project.requirements?.stories.length

  const fileCount =
    project.design?.files.length

  const testTotal = lastRun
    ? lastRun.passed + lastRun.failed + lastRun.errors
    : null


  const tabDetails: Record<TabName, string> = {

    Requirements:
      storyCount !== undefined
        ? String(storyCount)
        : '—',

    Design:
      fileCount !== undefined
        ? `${fileCount} files`
        : '—',

    Code:
      code && code.versions > 0
        ? `v${code.versions}`
        : '—',

    Tests:
      lastRun
        ? `${lastRun.passed}/${testTotal}`
        : '—',

    Review:
      review
        ? review.verdict === 'approve'
          ? '✓'
          : '!'
        : '—',

    App:
      project.app_ui?.available
        ? 'web page'
        : '—',
  }


  return (
    <section className="min-w-0 space-y-5">

      {/* Page header */}

      <header>

        <p className="mb-2 text-xs font-medium text-ink-muted">
          {session.title} / Delivery
        </p>

        <div className="flex flex-wrap items-end justify-between gap-4">

          <div>

            <h1 className="h1">
              Delivery studio
            </h1>

            <p className="mt-2 text-sm text-ink-muted">
              Everything the team delivered for this request,
              with the proof behind it.
            </p>

          </div>

          <div className="flex flex-wrap items-center gap-2">

            <Tag tone={
              session.run_label === 'offline_demo'
                ? 'lemon'
                : 'mint'
            }>

              ● {
                session.run_label === 'offline_demo'
                  ? 'Offline demo · fixed data'
                  : 'Live run'
              }

            </Tag>

            <ExportMenu sessionId={id} />

            <Button
              variant="secondary"
              aria-label="Refresh delivery"
              title="Refresh delivery"
              className="px-3"
              onClick={() => setRefresh(value => value + 1)}
            >
              <RefreshCw size={16} />
            </Button>

          </div>

        </div>

      </header>


      {/* Partial or incomplete data warnings */}

      {session.status !== 'completed' && (

        <div
          role="status"
          className="rounded-xl bg-lemon-tint p-4 text-sm text-lemon-text"
        >
          Project status: <b>{session.status}</b>.
          Some delivery outputs may not be available yet.
        </div>

      )}

      {session.error && (

        <div
          role="alert"
          className="rounded-xl bg-peach-tint p-4 text-sm text-peach-text"
        >
          {session.error}
        </div>

      )}

      {unavailable.length > 0 && (

        <div
          role="status"
          className="flex items-start gap-3 rounded-xl bg-lemon-tint p-4 text-sm text-lemon-text"
        >

          <AlertCircle
            size={18}
            className="shrink-0"
          />

          <p>
            Some API data is unavailable:
            {' '}{unavailable.join(', ')}.
            Refresh the delivery to try again.
          </p>

        </div>

      )}


      {/* Six summary cards */}

      <DeliverySummary
        project={project}
        runs={runs}
        traceability={traceability}
        review={review}
      />


      {/* Left navigation and right content panel */}

      <div className="grid min-w-0 items-start gap-5 lg:grid-cols-[200px_minmax(0,1fr)]">

        <aside className="space-y-5">

          <nav
            aria-label="Delivery sections"
            className="grid grid-cols-2 gap-1 sm:grid-cols-3 lg:grid-cols-1"
          >

            {tabs.map(tab => (

              <button
                key={tab}
                type="button"
                aria-pressed={activeTab === tab}
                onClick={() => setActiveTab(tab)}
                className={
                  `flex items-center justify-between gap-2 rounded-xl px-3 py-3 text-left text-sm font-semibold transition ${activeTab === tab
                    ? 'bg-indigo-tint text-indigo-text'
                    : 'text-ink-muted hover:bg-white'
                  }`
                }
              >

                <span>{tab}</span>

                <span className={
                  `text-xs ${activeTab === tab
                    ? 'text-indigo-text'
                    : 'text-ink-soft'
                  }`
                }>
                  {tabDetails[tab]}
                </span>

              </button>

            ))}

          </nav>


          {/* Use the backend-generated delivery instructions. */}

          <Card className="space-y-3 p-4">

            <h3 className="text-sm font-extrabold">
              Run it yourself
            </h3>

            {code?.tests ? (

              <pre className="overflow-x-auto rounded-xl bg-mist p-3 font-mono text-xs leading-relaxed">
                python -m pytest -q
              </pre>

            ) : (

              <p className="text-xs text-ink-muted">
                No generated test files are available.
              </p>

            )}

            <p className="text-xs leading-relaxed text-ink-muted">
              See How to Run in the delivery report
              for project-specific installation
              and startup instructions.
            </p>

            <a
              href={`/api/projects/${id}/export?format=markdown`}
              className="block text-xs font-bold text-indigo-text hover:underline"
            >
              Download delivery instructions
            </a>

          </Card>

        </aside>


        <Card className="min-w-0 p-5 md:p-7">

          {activeTab === 'Requirements' && (

            <RequirementsTab
              requirements={project.requirements}
              traceability={traceability}
            />

          )}

          {activeTab === 'Design' && (

            <DesignTab
              design={project.design}
            />

          )}

          {activeTab === 'Code' && (

            <CodeTab
              projectId={id}
              code={code?.code ?? null}
              versions={code?.versions ?? null}
            />

          )}

          {activeTab === 'Tests' && (

            <TestsTab
              runs={runs}
              tests={code?.tests ?? null}
              fixRounds={
                tests?.fix_rounds ?? project.fix_rounds
              }
              stopReason={
                tests?.stop_reason
                ?? session.stop_reason
                ?? null
              }
            />

          )}

          {activeTab === 'Review' && (

            <ReviewTab review={review} />

          )}

          {activeTab === 'App' && (

            <AppTab
              projectId={id}
              info={project.app_ui ?? null}
              completed={session.status === 'completed'}
            />

          )}

        </Card>

      </div>

    </section>
  )
}


export default function DeliveryStudio() {

  const { id } = useParams()

  return id
    ? <ProjectDelivery key={id} id={id} />
    : <ProjectSelection />
}
