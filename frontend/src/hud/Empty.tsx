import { STAGE_LABELS } from '../types'
import type { Project, StageName } from '../types'

/** Placeholder for a tab/section whose data is missing: running -> awaiting, error/skipped -> reason. */
export function Empty({ project, stage, what }: { project: Project | null; stage: StageName; what: string }) {
  if (!project) {
    return (
      <div className="empty">
        <div className="glyph">◇</div>
        No project open. Describe a build and hit FORGE.
      </div>
    )
  }
  const s = project.stages?.[stage]
  if (s?.state === 'error') {
    return (
      <div className="empty" style={{ color: 'var(--red)' }}>
        <div className="glyph">✕</div>
        {what} failed{s.message ? `: ${s.message}` : ''}
      </div>
    )
  }
  if (s?.state === 'skipped') {
    return (
      <div className="empty" style={{ color: 'var(--amber)' }}>
        <div className="glyph">⤼</div>
        {what} skipped{s.message ? `: ${s.message}` : ''}
      </div>
    )
  }
  if (project.status === 'running' && (!s || s.state === 'pending' || s.state === 'running')) {
    return (
      <div className="empty">
        <div className="spinner" />
        <div>awaiting {STAGE_LABELS[stage]}…</div>
      </div>
    )
  }
  return (
    <div className="empty">
      <div className="glyph">◌</div>
      {what} not available
    </div>
  )
}

export const money = (v: number | null | undefined, cur = 'EUR') =>
  v == null || Number.isNaN(v)
    ? '—'
    : new Intl.NumberFormat('en-IE', { style: 'currency', currency: cur || 'EUR' }).format(v)
