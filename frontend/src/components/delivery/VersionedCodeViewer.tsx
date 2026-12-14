
// Owner: Azra
// Task: GA-08

import {
  useEffect,
  useMemo,
  useState,
} from 'react'

import {
  GitCompare,
  Loader2,
  AlertCircle,
} from 'lucide-react'

import { Link } from 'react-router-dom'

import { api } from '../../services/api'
import { Tag } from '../common/Tag'
import { computeDiff } from './codeDiff'

import type {
  CodeBundle,
} from '../../types/project'

import type {
  DiffLine,
} from './codeDiff'


interface Props {
  projectId: string
  latestCode: CodeBundle | null
  versions: number | null
}

interface VersionData {
  version: number
  code: CodeBundle
  previous: CodeBundle | null
  comparisonError: string | null
}


export function VersionedCodeViewer({
  projectId,
  latestCode,
  versions,
}: Props) {

  const latestVersion = versions ?? 0

  const [selectedVersion, setSelectedVersion] =
    useState<number | null>(null)

  const version = Math.min(
    selectedVersion ?? latestVersion,
    latestVersion
  )

  const [selectedPath, setSelectedPath] =
    useState<string | null>(null)

  const [versionData, setVersionData] =
    useState<VersionData | null>(null)

  const [loading, setLoading] =
    useState(true)

  const [error, setError] =
    useState<string | null>(null)

  const [showDiff, setShowDiff] =
    useState(false)

  const [retry, setRetry] =
    useState(0)


  // Fetch the selected version and its predecessor.

  useEffect(() => {

    let active = true

    if (version < 1) {

      setLoading(false)
      setVersionData(null)

      return

    }

    setLoading(true)
    setError(null)
    setVersionData(null)

    async function loadVersion() {

      try {

        const current =
          version === latestVersion && latestCode
            ? latestCode
            : (await api.code(
                projectId,
                version
              )).code

        let previous: CodeBundle | null = null
        let comparisonError: string | null = null

        if (version > 1) {

          try {

            const response = await api.code(
              projectId,
              version - 1
            )

            previous = response.code

          } catch {

            comparisonError =
              'The previous version could not be loaded.'

          }
        }

        if (active) {

          setVersionData({
            version,
            code: current,
            previous,
            comparisonError,
          })

        }

      } catch (err) {

        if (active) {

          setError(
            err instanceof Error
              ? err.message
              : 'Could not load this code version.'
          )

        }

      } finally {

        if (active) {
          setLoading(false)
        }

      }
    }

    void loadVersion()

    return () => {
      active = false
    }

  }, [
    projectId,
    version,
    latestVersion,
    latestCode,
    retry,
  ])


  const data =
    versionData?.version === version
      ? versionData
      : null

  const files = data?.code.files ?? []

  const selectedFile =
    files.find(file => file.path === selectedPath)
    ?? files[0]

  const previousFile =
    data?.previous?.files.find(
      file => file.path === selectedFile?.path
    )

  const canCompare =
    version > 1 &&
    data?.previous != null


  const diff = useMemo(() => {

    if (!selectedFile || !canCompare) {
      return []
    }

    return computeDiff(
      previousFile?.content ?? '',
      selectedFile.content
    )

  }, [
    selectedFile,
    previousFile,
    canCompare,
  ])


  const addedCount = diff.filter(
    line => line.kind === 'added'
  ).length

  const removedCount = diff.filter(
    line => line.kind === 'removed'
  ).length

  const addedLines = new Set(
    diff
      .filter(line => line.kind === 'added')
      .map(line => line.newLine)
  )

  const removedFiles =
    data?.previous?.files.filter(
      oldFile => !files.some(
        file => file.path === oldFile.path
      )
    ) ?? []


  if (latestVersion < 1) {

    return (
      <div className="rounded-2xl bg-mist p-10 text-center text-sm text-ink-muted">
        No generated code versions are available.
      </div>
    )

  }


  return (
    <div className="space-y-5">

      {/* Version selection */}

      <div className="flex flex-wrap items-center justify-end gap-3">

        <div
          aria-label="Code versions"
          className="flex flex-wrap gap-1 rounded-xl bg-mist p-1"
        >

          {Array.from(
            { length: latestVersion },
            (_, index) => index + 1
          ).map(item => (

            <button
              key={item}
              type="button"
              aria-pressed={version === item}
              onClick={() => setSelectedVersion(item)}
              className={
                `rounded-lg px-3 py-2 text-xs font-bold transition ${
                  version === item
                    ? 'bg-white text-ink shadow-sm'
                    : 'text-ink-muted hover:text-indigo-text'
                }`
              }
            >

              v{item} · {
                item === 1
                  ? 'first code'
                  : `after fix ${item - 1}`
              }

            </button>

          ))}

        </div>

      </div>


      {/* Loading and error states */}

      {loading && (
        <div className="flex items-center justify-center gap-3 rounded-2xl bg-mist p-12">

          <Loader2
            size={22}
            className="animate-spin text-indigo"
          />

          <p className="text-sm text-ink-muted">
            Loading version {version}…
          </p>

        </div>
      )}

      {!loading && error && (
        <div
          role="alert"
          className="space-y-3 rounded-xl bg-peach-tint p-4 text-peach-text"
        >

          <div className="flex items-center gap-2">

            <AlertCircle size={18} />

            <p className="text-sm">
              {error}
            </p>

          </div>

          <button
            type="button"
            className="btn-secondary"
            onClick={() => setRetry(value => value + 1)}
          >
            Try again
          </button>

        </div>
      )}


      {!loading && !error && data && (

        <>

          {/* Source file selection */}

          <div className="flex flex-wrap gap-2">

            {files.map(file => (

              <button
                key={file.path}
                type="button"
                aria-pressed={
                  file.path === selectedFile?.path
                }
                onClick={() => setSelectedPath(file.path)}
                className={
                  `rounded-full border px-4 py-2 font-mono text-xs font-bold transition ${
                    file.path === selectedFile?.path
                      ? 'border-indigo bg-indigo-tint text-indigo-text'
                      : 'border-line bg-white text-ink-muted hover:border-indigo'
                  }`
                }
              >
                {file.path}
              </button>

            ))}

          </div>


          {/* Real developer notes */}

          {data.code.notes && (

            <p className="text-sm leading-relaxed text-ink-muted">
              {data.code.notes}
            </p>

          )}


          {/* Comparison controls */}

          {canCompare && selectedFile && (

            <div className="flex flex-wrap items-center justify-between gap-3">

              <div className="flex flex-wrap items-center gap-2">

                <span className="text-xs text-ink-muted">
                  v{version - 1} → v{version}
                </span>

                <Tag tone="mint">
                  +{addedCount} lines
                </Tag>

                <Tag tone="peach">
                  -{removedCount} lines
                </Tag>

                {addedCount === 0 &&
                  removedCount === 0 && (

                    <Tag tone="gray">
                      No changes
                    </Tag>

                  )}

              </div>

              <button
                type="button"
                aria-pressed={showDiff}
                onClick={() => setShowDiff(value => !value)}
                className="btn-secondary"
              >

                <GitCompare size={16} />

                {showDiff
                  ? 'Show code'
                  : 'Show diff'}

              </button>

            </div>

          )}


          {data.comparisonError && (

            <p
              role="status"
              className="rounded-xl bg-lemon-tint p-3 text-xs text-lemon-text"
            >
              {data.comparisonError}
              {' '}Showing source code without comparison.
            </p>

          )}


          {removedFiles.length > 0 && (

            <div className="rounded-xl bg-peach-tint p-3">

              <p className="text-xs font-bold text-peach-text">
                Removed files
              </p>

              <ul className="mt-2 space-y-1 font-mono text-xs">

                {removedFiles.map(file => (
                  <li key={file.path}>
                    {file.path}
                  </li>
                ))}

              </ul>

            </div>

          )}


          {/* Opens the workspace with this file picked in the Build Canopy */}

          {selectedFile && (

            <Link
              to={`/workspace/${projectId}?node=${encodeURIComponent(selectedFile.path)}`}
              className="block w-fit text-xs font-bold text-indigo-text hover:underline"
            >
              Show in canopy
            </Link>

          )}


          {/* Code or unified diff */}

          {selectedFile ? (

            <div className="max-h-[620px] overflow-auto rounded-2xl bg-ink py-4">

              <div className="min-w-max font-mono text-[12px] leading-7">

                {showDiff && canCompare ? (

                  diff.map((line, index) => (

                    <DiffRow
                      key={index}
                      line={line}
                    />

                  ))

                ) : (

                  selectedFile.content
                    .replace(/\r\n/g, '\n')
                    .split('\n')
                    .map((line, index) => {

                      const changed =
                        canCompare &&
                        addedLines.has(index + 1)

                      return (

                        <div
                          key={index}
                          className={
                            `flex border-l-4 pr-5 ${
                              changed
                                ? 'border-mint bg-mint/15'
                                : 'border-transparent hover:bg-white/5'
                            }`
                          }
                        >

                          <span className="w-12 shrink-0 select-none pr-4 text-right text-ink-soft">

                            {index + 1}

                          </span>

                          <code className="whitespace-pre text-[#E1E4F3]">

                            {line || ' '}

                          </code>

                        </div>

                      )
                    })

                )}

              </div>

            </div>

          ) : (

            <p className="rounded-xl bg-mist p-6 text-sm text-ink-muted">
              No source files in this version.
            </p>

          )}


          {/* Diff legend */}

          {canCompare && selectedFile && (

            <div className="flex flex-wrap gap-4 text-xs text-ink-muted">

              <span className="flex items-center gap-2">

                <span className="h-3 w-3 rounded-sm bg-mint" />

                Added or changed lines

              </span>

              {showDiff && (

                <span className="flex items-center gap-2">

                  <span className="h-3 w-3 rounded-sm bg-peach" />

                  Removed lines

                </span>

              )}

            </div>

          )}

        </>

      )}

    </div>
  )
}


function DiffRow({
  line,
}: {
  line: DiffLine
}) {

  const looks = {

    unchanged:
      'border-transparent text-[#E1E4F3]',

    added:
      'border-mint bg-mint/15 text-[#A7F3D0]',

    removed:
      'border-peach bg-peach/15 text-[#FECACA]',

  }

  const symbol =
    line.kind === 'added'
      ? '+'
      : line.kind === 'removed'
        ? '-'
        : ' '


  return (
    <div
      className={
        `flex border-l-4 pr-5 ${looks[line.kind]}`
      }
    >

      <span className="w-10 shrink-0 select-none text-center text-ink-soft">
        {line.oldLine ?? ''}
      </span>

      <span className="w-10 shrink-0 select-none text-center text-ink-soft">
        {line.newLine ?? ''}
      </span>

      <span className="w-6 shrink-0 select-none text-center">
        {symbol}
      </span>

      <code className="whitespace-pre">
        {line.text || ' '}
      </code>

    </div>
  )
}
