import { useForge } from '../store'
import { Panel } from './Panel'

export function ProjectList() {
  const projects = useForge((s) => s.projects)
  const current = useForge((s) => s.project?.id)
  const openProject = useForge((s) => s.openProject)
  const setMobileView = useForge((s) => s.setMobileView)
  const open = async (id: string) => {
    await openProject(id)
    if (window.matchMedia('(max-width: 760px)').matches) setMobileView('3d')
  }
  return (
    <Panel className="projects pad">
      <h3 className="panel-title">PROJECTS</h3>
      {projects.length === 0 ? (
        <div className="muted" style={{ fontSize: 14 }}>No saved projects yet.</div>
      ) : (
        <ul className="projlist">
          {projects.map((p) => (
            <li key={p.id} className={p.id === current ? 'active' : ''} onClick={() => open(p.id)} title={p.title}>
              <span className={`dot ${p.status}`} />
              <span className="t">{p.title}</span>
            </li>
          ))}
        </ul>
      )}
    </Panel>
  )
}
