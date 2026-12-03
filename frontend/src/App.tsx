import { useEffect } from 'react'
import { useForge } from './store'
import { sampleProject, samplePartial, sampleRunning } from './dev/sampleProject'
import { TopBar } from './hud/TopBar'
import { MissionPanel } from './hud/MissionPanel'
import { PipelineTracker } from './hud/PipelineTracker'
import { ProjectList } from './hud/ProjectList'
import { InfoPanel } from './hud/InfoPanel'
import { BottomBar } from './hud/BottomBar'
import { HoloCanvas } from './three/HoloCanvas'

function App() {
  useEffect(() => {
    const { init, loadProject } = useForge.getState()
    const sample = new URLSearchParams(window.location.search).get('sample')
    if (sample) {
      // dev-only: no backend needed. ?sample=1 | running | partial
      useForge.setState({ health: { mock: true, cad_available: false } })
      loadProject(sample === 'running' ? sampleRunning : sample === 'partial' ? samplePartial : sampleProject)
      return
    }
    void init()
  }, [])

  return (
    <div className="app">
      <div className="area-top"><TopBar /></div>
      <div className="area-left">
        <MissionPanel />
        <PipelineTracker />
        <ProjectList />
      </div>
      <div className="area-center"><HoloCanvas /></div>
      <div className="area-right"><InfoPanel /></div>
      <div className="area-bottom"><BottomBar /></div>
    </div>
  )
}

export default App
