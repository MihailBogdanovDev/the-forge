import { useState } from 'react'
import { useForge } from '../store'
import { Panel } from './Panel'

export function MissionPanel() {
  const forge = useForge((s) => s.forge)
  const running = useForge((s) => s.project?.status === 'running')
  const error = useForge((s) => s.error)
  const [text, setText] = useState('')
  const submit = () => {
    if (!running && text.trim()) forge(text)
  }
  return (
    <Panel className="mission pad">
      <h3 className="panel-title">MISSION</h3>
      <textarea
        value={text}
        placeholder="> describe what you want to build…  e.g. a smart plant watering station"
        onChange={(e) => setText(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) submit()
        }}
      />
      <button className="btn wide" disabled={running || !text.trim()} onClick={submit}>
        {running ? 'FORGING…' : 'FORGE ▸'}
      </button>
      {error && <div className="error-box">{error}</div>}
    </Panel>
  )
}
