import { useEffect, useState } from 'react'
import { useForge } from '../store'
import { Panel } from './Panel'

export function TopBar() {
  const health = useForge((s) => s.health)
  const project = useForge((s) => s.project)
  const [now, setNow] = useState(() => new Date())
  useEffect(() => {
    const t = setInterval(() => setNow(new Date()), 30_000)
    return () => clearInterval(t)
  }, [])
  const hh = now.toTimeString().slice(0, 5)
  return (
    <Panel className="topbar">
      <div className="logo">
        ◢ THE <b>FORGE</b>
      </div>
      <div className="sep" />
      <div className="proj">
        project: <em>{project?.title ?? '— none —'}</em>
      </div>
      <div className="spacer" />
      {project?.status === 'running' && <span className="badge cyan">RUNNING</span>}
      {health?.mock && <span className="badge">DEMO</span>}
      {health && !health.cad_available && <span className="badge red" title="uv sync --extra cad">NO CAD</span>}
      {!health && <span className="offline">backend offline</span>}
      <span className="clock">⟳ {hh}</span>
    </Panel>
  )
}
