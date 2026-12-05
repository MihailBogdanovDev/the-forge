import { useForge } from '../store'
import { STAGES, STAGE_LABELS } from '../types'
import type { StageState } from '../types'
import { Panel } from './Panel'

const ICON: Record<StageState, string> = { pending: '○', running: '', done: '✔', error: '✕', skipped: '⤼' }

export function PipelineTracker() {
  const project = useForge((s) => s.project)
  const retry = useForge((s) => s.retry)
  const running = project?.status === 'running'
  const firstError = STAGES.map((n) => project?.stages?.[n]).find((s) => s?.state === 'error' && s.message)?.message
  return (
    <Panel className="pad">
      <h3 className="panel-title">PIPELINE</h3>
      <ul className="stages">
        {STAGES.map((name) => {
          const st = project?.stages?.[name]
          const state: StageState = st?.state ?? 'pending'
          return (
            <li key={name} className={`stage ${state}`}>
              <span className="ico">{state === 'running' ? <span className="spinner" /> : ICON[state]}</span>
              <span>{STAGE_LABELS[name]}</span>
              {state === 'running' ? (
                <span className="bar" />
              ) : (state === 'error' || state === 'skipped') && !running ? (
                <button className="retry-mini" onClick={() => void retry()} title="Rerun every stage that did not finish; finished stages are kept">
                  ↻ RETRY
                </button>
              ) : (
                <span />
              )}
              {st?.message && (state === 'error' || state === 'skipped' || state === 'running') && (
                <span className="msg">{st.message}</span>
              )}
            </li>
          )
        })}
      </ul>
      {project?.status === 'error' && firstError && (
        <p className="msg" role="alert">{firstError}</p>
      )}
      {project?.status === 'error' && (
        <button className="btn red small wide" onClick={() => void retry()}>
          ↻ RETRY FAILED
        </button>
      )}
    </Panel>
  )
}
