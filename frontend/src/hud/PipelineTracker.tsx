import { useForge } from '../store'
import { STAGES, STAGE_LABELS } from '../types'
import type { StageState } from '../types'
import { Panel } from './Panel'

const ICON: Record<StageState, string> = { pending: '○', running: '', done: '✔', error: '✕', skipped: '⤼' }

export function PipelineTracker() {
  const project = useForge((s) => s.project)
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
              {state === 'running' ? <span className="bar" /> : <span />}
              {st?.message && (state === 'error' || state === 'skipped' || state === 'running') && (
                <span className="msg">{st.message}</span>
              )}
            </li>
          )
        })}
      </ul>
    </Panel>
  )
}
