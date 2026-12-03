import { useForge } from '../../store'
import { Empty } from '../Empty'

const KIND: Record<string, string> = { video: '▶', article: '☰', docs: '▤' }

export function LearnTab() {
  const project = useForge((s) => s.project)
  const topics = project?.learning?.topics ?? []
  if (topics.length === 0) return <Empty project={project} stage="learn" what="Learning resources" />
  return (
    <div>
      {topics.map((t, i) => (
        <div className="card" key={i}>
          <h4>{t.topic}</h4>
          <p style={{ color: 'var(--text-dim)' }}>{t.why_it_matters}</p>
          <div className="links">
            {(t.resources ?? []).map((r, k) => (
              <a key={k} href={r.url} target="_blank" rel="noreferrer">
                {KIND[r.kind] ?? '•'} {r.title}
                {r.minutes != null && <small>{r.minutes} min</small>}
              </a>
            ))}
          </div>
        </div>
      ))}
    </div>
  )
}
