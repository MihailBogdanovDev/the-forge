import { useEffect, useRef, useState } from 'react'
import type { Asset } from '../../types'
import { useForge } from '../../store'
import { Empty, money } from '../Empty'

const TIER_BADGE: Record<Asset['tier'], { text: string; cls: string }> = {
  kicad: { text: 'KICAD', cls: 'blue' },
  vendor: { text: 'VENDOR', cls: 'green' },
  user: { text: 'USER', cls: 'violet' },
  library: { text: 'LIBRARY', cls: 'amber' },
  procedural: { text: 'BUILT-IN', cls: 'grey' },
}

export function ModelBadge({ asset }: { asset: Asset | undefined }) {
  if (!asset) return null
  const b = TIER_BADGE[asset.tier] ?? TIER_BADGE.procedural
  const tip = [asset.attribution, asset.license, asset.note].filter(Boolean).join(' · ')
  return (
    <span className={`chip static ${b.cls}`} title={tip || b.text}>
      {b.text}
    </span>
  )
}

/** Re-run button, per-part source list and unique credits for the resolved 3D models. */
function ModelsSection() {
  const project = useForge((s) => s.project)
  const select = useForge((s) => s.selectPart)
  const [busy, setBusy] = useState(false)
  const [credits, setCredits] = useState(false)
  if (!project?.scene?.parts?.length) return null
  const assets = project.models?.parts ?? {}
  const running = project.status === 'running'
  const unique = new Map<string, string>()
  for (const a of Object.values(assets)) {
    if (a.tier !== 'procedural' && (a.attribution || a.license)) unique.set(`${a.attribution ?? ''}|${a.license ?? ''}`, [a.attribution, a.license].filter(Boolean).join(' — '))
  }
  const run = async () => {
    setBusy(true)
    await useForge.getState().rerunModels()
    setBusy(false)
  }
  return (
    <div className="models-sec">
      <div className="section-h">
        3D models{' '}
        <button className="chip models-btn" disabled={running || busy} onClick={run} title="Re-resolve real CAD models (no LLM cost)">
          ⟳ MODELS
        </button>
      </div>
      {project.scene.parts.map((p) => (
        <div key={p.id} className="row models-row" onClick={() => select(p.id)}>
          <span className="name">{p.label}</span>
          <span className="meta">
            <ModelBadge asset={assets[p.id]} />
            {!assets[p.id] && <span>built-in</span>}
          </span>
        </div>
      ))}
      {unique.size > 0 && (
        <div className="credits">
          <button className="chip" onClick={() => setCredits((v) => !v)}>
            {credits ? '▾' : '▸'} Credits ({unique.size})
          </button>
          {credits && (
            <ul>
              {[...unique.values()].map((c) => (
                <li key={c}>{c}</li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  )
}

export function PartsTab() {
  const project = useForge((s) => s.project)
  const selected = useForge((s) => s.selectedPartId)
  const hovered = useForge((s) => s.hoveredPartId)
  const select = useForge((s) => s.selectPart)
  const hover = useForge((s) => s.hoverPart)
  const selRef = useRef<HTMLDivElement | null>(null)

  useEffect(() => {
    selRef.current?.scrollIntoView({ block: 'nearest', behavior: 'smooth' })
  }, [selected])

  const bom = project?.bom
  const items = bom?.items ?? []
  const components = project?.design?.components ?? []

  if (!bom || items.length === 0) {
    // fall back to the design's component list so the tab is still useful
    if (components.length > 0) {
      return (
        <div>
          <div className="section-h">Components (prices pending)</div>
          {components.map((c) => (
            <div
              key={c.id}
              ref={selected === c.id ? selRef : undefined}
              className={`row ${c.owned ? 'owned' : ''} ${selected === c.id ? 'sel' : ''}`}
              onClick={() => select(c.id)}
              onMouseEnter={() => hover(c.id)}
              onMouseLeave={() => hover(null)}
            >
              <span className="name">{c.name}</span>
              <span className="qty">x{c.qty}</span>
              <span className="meta">{c.role}</span>
            </div>
          ))}
          <Empty project={project} stage="source_parts" what="Bill of materials" />
          <ModelsSection />
        </div>
      )
    }
    return <Empty project={project} stage="source_parts" what="Bill of materials" />
  }

  return (
    <div>
      <div className="section-h">Bill of materials</div>
      {items.map((it, i) => {
        const id = it.component_id
        return (
          <div
            key={`${id}-${i}`}
            ref={selected === id ? selRef : undefined}
            className={`row ${it.owned ? 'owned' : ''} ${selected === id ? 'sel' : ''} ${hovered === id && selected !== id ? 'hov' : ''}`}
            onClick={() => select(id)}
            onMouseEnter={() => hover(id)}
            onMouseLeave={() => hover(null)}
          >
            <span className="name">{it.name}</span>
            <span className="qty">x{it.qty}</span>
            <span className="meta">
              <ModelBadge asset={project?.models?.parts?.[id]} />
              {it.owned && <span className="chip green static">OWNED</span>}
              {it.vendor && <span>{it.vendor}</span>}
              {it.url && (
                <a href={it.url} target="_blank" rel="noreferrer" onClick={(e) => e.stopPropagation()}>
                  link ↗
                </a>
              )}
            </span>
            <span className={`price ${it.unit_price == null ? 'none' : ''}`}>
              {it.unit_price == null ? 'no price' : money(it.unit_price, it.currency || bom.currency)}
            </span>
            {it.notes && <span className="notes">{it.notes}</span>}
            {it.alternatives?.length > 0 && (
              <span className="notes">
                alt:{' '}
                {it.alternatives.map((a, k) => (
                  <span key={k} style={{ marginRight: 8 }}>
                    {a.url ? (
                      <a href={a.url} target="_blank" rel="noreferrer" onClick={(e) => e.stopPropagation()}>
                        {a.vendor}
                      </a>
                    ) : (
                      a.vendor
                    )}{' '}
                    {a.unit_price != null && <span className="mono">{money(a.unit_price, bom.currency)}</span>}
                  </span>
                ))}
              </span>
            )}
          </div>
        )
      })}
      <div className="totals">
        <div className="t">
          <span>TOTAL (all parts)</span>
          <span>{money(bom.total_estimate, bom.currency)}</span>
        </div>
        <div className="t big">
          <span>TO BUY</span>
          <b>{money(bom.total_excluding_owned, bom.currency)}</b>
        </div>
        {bom.priced_on && <div className="t"><span>priced on</span><span>{bom.priced_on}</span></div>}
      </div>
      {bom.disclaimer && <div className="disclaimer">{bom.disclaimer}</div>}
      <ModelsSection />
    </div>
  )
}
