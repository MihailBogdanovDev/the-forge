import { useEffect, useState } from 'react'
import { useForge } from '../../store'
import { Empty } from '../Empty'
import { isAssemblyScene } from '../../three/assembly'

function useChecks(projectId: string | undefined) {
  const key = projectId ? `forge:guide:${projectId}` : null
  const [checked, setChecked] = useState<number[]>([])
  useEffect(() => {
    if (!key) return setChecked([])
    try {
      const raw = localStorage.getItem(key)
      setChecked(raw ? (JSON.parse(raw) as number[]) : [])
    } catch {
      setChecked([])
    }
  }, [key])
  const toggle = (n: number) => {
    setChecked((cur) => {
      const next = cur.includes(n) ? cur.filter((x) => x !== n) : [...cur, n]
      if (key) {
        try {
          localStorage.setItem(key, JSON.stringify(next))
        } catch {
          /* storage full or blocked: keep in memory */
        }
      }
      return next
    })
  }
  return [checked, toggle] as const
}

export function GuideTab() {
  const project = useForge((s) => s.project)
  const selected = useForge((s) => s.selectedPartId)
  const select = useForge((s) => s.selectPart)
  const [checked, toggle] = useChecks(project?.id)
  const [open, setOpen] = useState<number | null>(null)
  const stepView = useForge((s) => s.stepView)
  const setStepView = useForge((s) => s.setStepView)
  const canShow = isAssemblyScene(project?.scene)

  const steps = project?.guide?.steps ?? []
  if (steps.length === 0) return <Empty project={project} stage="guide" what="Build guide" />

  const names = Object.fromEntries((project?.design?.components ?? []).map((c) => [c.id, c.name]))
  const total = steps.reduce((a, s) => a + (s.minutes || 0), 0)
  const doneCount = steps.filter((s) => checked.includes(s.n)).length

  return (
    <div>
      <div className="section-h">
        Build guide · {doneCount}/{steps.length} done · ~{Math.round((total / 60) * 10) / 10} h
      </div>
      {steps.map((s) => {
        const isOpen = open === s.n
        const done = checked.includes(s.n)
        const hl = !!selected && (s.parts_used ?? []).includes(selected)
        return (
          <div key={s.n} className={`step ${done ? 'done' : ''} ${hl ? 'hl' : ''}`}>
            <div className="step-head" onClick={() => setOpen(isOpen ? null : s.n)}>
              <input
                type="checkbox"
                className="check"
                checked={done}
                onClick={(e) => e.stopPropagation()}
                onChange={() => toggle(s.n)}
                aria-label={`Step ${s.n} done`}
              />
              <div>
                <div className="ttl">
                  <span className="n">{String(s.n).padStart(2, '0')} </span>
                  {s.title}
                </div>
                <div className="sum">{s.summary}</div>
              </div>
              <div className="step-right">
                <span className="min">{s.minutes ? `${s.minutes}m` : ''}</span>
                {canShow && (
                  <button
                    className={`btn small show-btn ${stepView === s.n ? 'active' : ''}`}
                    onClick={(e) => {
                      e.stopPropagation()
                      setStepView(stepView === s.n ? null : s.n)
                    }}
                    title="Animate the 3D view to the state after this step"
                  >
                    {stepView === s.n ? '■ SHOWING' : '▶ SHOW'}
                  </button>
                )}
              </div>
            </div>
            {isOpen && (
              <div className="step-body">
                {s.details?.length > 0 && (
                  <ul>
                    {s.details.map((d, i) => (
                      <li key={i}>{d.replace(/^\s*[-*]\s*/, '')}</li>
                    ))}
                  </ul>
                )}
                {s.warnings?.map((w, i) => (
                  <div className="warn" key={i}>{w}</div>
                ))}
                {s.checkpoint && (
                  <div className="checkpoint"><b>CHECKPOINT</b>{s.checkpoint}</div>
                )}
                {s.tools_used?.length > 0 && (
                  <div className="chips">
                    {s.tools_used.map((t) => (
                      <span key={t} className="chip static amber">⚒ {t}</span>
                    ))}
                  </div>
                )}
              </div>
            )}
            {s.parts_used?.length > 0 && (
              <div className="chips" style={{ padding: '0 10px 9px 40px', marginTop: 0 }}>
                {s.parts_used.map((p) => (
                  <span key={p} className={`chip ${selected === p ? 'sel' : ''}`} onClick={() => select(p)}>
                    {names[p] ?? p}
                  </span>
                ))}
              </div>
            )}
          </div>
        )
      })}
    </div>
  )
}
