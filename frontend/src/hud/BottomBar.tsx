import { useForge } from '../store'
import { Panel } from './Panel'

export function BottomBar() {
  const explode = useForge((s) => s.explode)
  const setExplode = useForge((s) => s.setExplode)
  const showEnclosure = useForge((s) => s.showEnclosure)
  const setShowEnclosure = useForge((s) => s.setShowEnclosure)
  const autoRotate = useForge((s) => s.autoRotate)
  const setAutoRotate = useForge((s) => s.setAutoRotate)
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
      <label className="toggle">
        <input type="checkbox" checked={showEnclosure} onChange={(e) => setShowEnclosure(e.target.checked)} />
        <span className="sw" />
        <span className="t">◇ ENCLOSURE</span>
      </label>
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
