import { useForge } from '../../store'
import { Empty, money } from '../Empty'
import type { Tool } from '../../types'

function Gauge({ score }: { score: number }) {
  const s = Math.max(0, Math.min(100, score))
  const R = 42
  const C = 2 * Math.PI * R
  const color = s >= 70 ? '#5dffa8' : s >= 40 ? '#ffb347' : '#ff5d6c'
  return (
    <svg width="112" height="112" viewBox="0 0 112 112">
      <circle cx="56" cy="56" r={R} fill="none" stroke="rgba(63,216,255,.15)" strokeWidth="7" />
      <circle
        cx="56"
        cy="56"
        r={R}
        fill="none"
        stroke={color}
        strokeWidth="7"
        strokeLinecap="butt"
        strokeDasharray={`${(s / 100) * C} ${C}`}
        transform="rotate(-90 56 56)"
        style={{ filter: `drop-shadow(0 0 5px ${color})`, transition: 'stroke-dasharray 1s ease-out' }}
      />
      <circle cx="56" cy="56" r="33" fill="none" stroke="rgba(63,216,255,.25)" strokeWidth="1" strokeDasharray="2 4" />
      <text x="56" y="58" textAnchor="middle" fontFamily="Orbitron, sans-serif" fontWeight="700" fontSize="26" fill="#fff">{Math.round(s)}</text>
      <text x="56" y="74" textAnchor="middle" fontFamily="Orbitron, sans-serif" fontSize="7" letterSpacing="2" fill="#8fb3c7">FEASIBILITY</text>
    </svg>
  )
}

function ToolList({ title, tools }: { title: string; tools: Tool[] | undefined }) {
  if (!tools || tools.length === 0) return null
  return (
    <>
      <div className="section-h">{title}</div>
      {tools.map((t, i) => (
        <div className="card" key={i}>
          <h4>
            {t.name}
            {t.est_price != null && <span className="mono" style={{ fontSize: 13, color: 'var(--amber)' }}>{money(t.est_price)}</span>}
          </h4>
          <p style={{ color: 'var(--text-dim)' }}>{t.why}</p>
        </div>
      ))}
    </>
  )
}

export function AssessTab() {
  const project = useForge((s) => s.project)
  const a = project?.assessment
  if (!a) return <Empty project={project} stage="assess" what="Assessment" />
  return (
    <div>
      <div className="gauge">
        <Gauge score={a.feasibility_score ?? 0} />
        <dl className="stats">
          <dt>Difficulty</dt>
          <dd style={{ textTransform: 'uppercase' }}>{a.difficulty}</dd>
          <dt>Time</dt>
          <dd>~{a.estimated_hours} h</dd>
          <dt>Cost</dt>
          <dd>{money(a.estimated_cost, project?.bom?.currency)}</dd>
        </dl>
      </div>
      {a.verdict && <div className="verdict">{a.verdict}</div>}

      {a.hazards?.length > 0 && (
        <>
          <div className="section-h" style={{ color: 'var(--red)' }}>Hazards</div>
          {a.hazards.map((h, i) => (
            <div className="warn red" key={i}>{h}</div>
          ))}
        </>
      )}

      {a.risks?.length > 0 && (
        <>
          <div className="section-h">Risks</div>
          {a.risks.map((r, i) => (
            <div className={`card sev-${r.severity}`} key={i} style={{ borderLeftWidth: 3 }}>
              <h4>
                {r.risk}
                <span className={`chip static ${r.severity === 'high' ? 'red' : r.severity === 'medium' ? 'amber' : 'green'}`}>{r.severity}</span>
              </h4>
              <p style={{ color: 'var(--text-dim)' }}>{r.mitigation}</p>
            </div>
          ))}
        </>
      )}

      {a.skill_gaps?.length > 0 && (
        <>
          <div className="section-h">Skill gaps</div>
          <div className="chips">
            {a.skill_gaps.map((g) => (
              <span key={g} className="chip static violet">{g}</span>
            ))}
          </div>
        </>
      )}

      <ToolList title="Tools required" tools={a.tools_required} />
      <ToolList title="Nice to have" tools={a.tools_optional} />
    </div>
  )
}
