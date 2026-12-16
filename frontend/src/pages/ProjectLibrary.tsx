// Owner: Melike. The remaining library layout belongs to AF-05.
import { useCallback, useEffect, useState } from 'react'
import { api } from '../services/api'
import type { ProjectSession } from '../types/project'
import { ProjectDeleteButton, ProjectDeleteNotices, useProjectDeletion } from '../components/library/ProjectDeleteControls'

type ProjectRow = Pick<ProjectSession, 'id' | 'title'>

export default function ProjectLibrary() {
  const [projects, setProjects] = useState<ProjectRow[]>([])
  const [loadError, setLoadError] = useState<string | null>(null)
  const reload = useCallback(() => {
    void api.history().then((rows) => {
      setProjects(rows)
      setLoadError(null)
    }).catch((e: unknown) => setLoadError(e instanceof Error ? e.message : 'Could not load projects'))
  }, [])
  useEffect(reload, [reload])
  const deletion = useProjectDeletion(reload)

  return <main>
    <h1>Your projects</h1>
    <ProjectDeleteNotices receipts={deletion.receipts} error={deletion.error} undo={deletion.undo} />
    {loadError && <p role="alert">{loadError}</p>}
    <ul>{projects.map((project) => <li key={project.id}>
      {project.title}{' '}
      <ProjectDeleteButton id={project.id} title={project.title} remove={deletion.remove} />
    </li>)}</ul>
  </main>
}
