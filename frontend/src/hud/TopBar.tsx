import { useEffect, useState } from 'react'
import { useForge } from '../store'
import { Panel } from './Panel'

export function TopBar() {
  const health = useForge((s) => s.health)
  const project = useForge((s) => s.project)
  const renderMode = useForge((s) => s.renderMode)
  const setRenderMode = useForge((s) => s.setRenderMode)
  const usage = project?.usage
  const showCost = !!usage && !project?.mock && !health?.mock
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
      {showCost && usage && (
        <span
          className="cost"
          title={`Estimated at list price
${usage.input_tokens.toLocaleString()} in · ${usage.output_tokens.toLocaleString()} out (${usage.thinking_tokens.toLocaleString()} thinking)
${usage.web_searches} web searches`}
        >
          ${usage.cost_usd.toFixed(2)}
        </span>
      )}
      <div className="seg" role="group" aria-label="Render mode">
        <button className={renderMode === 'holo' ? 'on' : ''} title="Hologram" aria-label="Hologram" onClick={() => setRenderMode('holo')}>
          ◈<span className="seg-t"> HOLOGRAM</span>
        </button>
        <button className={renderMode === 'real' ? 'on' : ''} title="Realistic" aria-label="Realistic" onClick={() => setRenderMode('real')}>
          ◼<span className="seg-t"> REALISTIC</span>
        </button>
      </div>
      {project?.status === 'running' && <span className="badge cyan">RUNNING</span>}
      {health?.mock && <span className="badge">DEMO</span>}
      {health && !health.cad_available && <span className="badge red" title="uv sync --extra cad">NO CAD</span>}
      {!health && <span className="offline">backend offline</span>}
      <span className="clock">⟳ {hh}</span>
    </Panel>
  )
}
