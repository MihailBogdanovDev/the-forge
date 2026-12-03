import { useForge } from '../store'
import { unreadErrors } from './logFormat'
import { Panel } from './Panel'

export function BottomBar() {
  const explode = useForge((s) => s.explode)
  const stepView = useForge((s) => s.stepView)
  const setStepView = useForge((s) => s.setStepView)
  const setExplode = useForge((s) => s.setExplode)
  const showEnclosure = useForge((s) => s.showEnclosure)
  const setShowEnclosure = useForge((s) => s.setShowEnclosure)
  const autoRotate = useForge((s) => s.autoRotate)
  const setAutoRotate = useForge((s) => s.setAutoRotate)
  const logOpen = useForge((s) => s.logOpen)
  const setLogOpen = useForge((s) => s.setLogOpen)
  const unread = useForge((s) => (s.logOpen ? 0 : unreadErrors(s.log, s.logSeenSeq)))
  const xray = useForge((s) => s.xray)
  const setXray = useForge((s) => s.setXray)
  const real = useForge((s) => s.renderMode === 'real')
  const cad = useForge((s) => s.project?.cad)
  const stl = cad?.stl_url ?? null
  return (
    <Panel className="bottombar">
      <span className="lbl">◀ ASSEMBLED</span>
      <div className="slider-wrap">
        <input
          type="range"
          min={0}
          max={1}
          step={0.005}
          value={explode}
          style={{ ['--p' as string]: `${explode * 100}%` }}
          onChange={(e) => setExplode(parseFloat(e.target.value))}
          aria-label="Explode assembly"
        />
      </div>
      <span className="lbl">EXPLODED ▶</span>
      {stepView != null && (
        <button className="btn small active" onClick={() => setStepView(null)} title="Leave step view">
          STEP {stepView} ✕
        </button>
      )}
      <label className="toggle">
        <input type="checkbox" checked={showEnclosure} onChange={(e) => setShowEnclosure(e.target.checked)} />
        <span className="sw" />
        <span className="t">◇ ENCLOSURE</span>
      </label>
      {real && (
        <label className="toggle">
          <input type="checkbox" checked={xray} onChange={(e) => setXray(e.target.checked)} />
          <span className="sw" />
          <span className="t">◌ X-RAY</span>
        </label>
      )}
      <button className={`btn small log-btn ${logOpen ? 'active' : ''}`} onClick={() => setLogOpen(!logOpen)} title="Toggle log (L)">
        ▤ LOG
        {unread > 0 && <span className="err-badge">{unread}</span>}
      </button>
      <a className={`btn small ${stl ? '' : 'disabled'}`} href={stl ?? undefined} download aria-disabled={!stl} title={stl ? 'Download STL' : 'No STL available'}>
        ⬇ STL
      </a>
      <label className="toggle">
        <input type="checkbox" checked={autoRotate} onChange={(e) => setAutoRotate(e.target.checked)} />
        <span className="sw" />
        <span className="t">⟲ AUTO</span>
      </label>
    </Panel>
  )
}
