import { useForge } from '../../store'
import { Empty } from '../Empty'

export function PriorArtTab() {
  const project = useForge((s) => s.project)
  const items = project?.prior_art?.items ?? []
  if (items.length === 0) return <Empty project={project} stage="research" what="Prior art" />
  return (
    <div>
      {items.map((it, i) => (
        <div className="card" key={i}>
          <h4>
            <a href={it.url} target="_blank" rel="noreferrer">{it.title} ↗</a>
            <span className="chip static">{it.kind}</span>
          </h4>
          <p>{it.summary}</p>
          {it.takeaways?.length > 0 && (
            <ul>
              {it.takeaways.map((t, k) => (
                <li key={k}>{t}</li>
              ))}
            </ul>
          )}
        </div>
      ))}
    </div>
  )
}
