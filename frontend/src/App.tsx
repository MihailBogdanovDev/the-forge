import { useEffect } from 'react'
import { useForge } from './store'
import { sampleProject, samplePartial, sampleRunning, sampleLog } from './dev/sampleProject'
import { TopBar } from './hud/TopBar'
import { MissionPanel } from './hud/MissionPanel'
import { PipelineTracker } from './hud/PipelineTracker'
import { ProjectList } from './hud/ProjectList'
import { InfoPanel } from './hud/InfoPanel'
import { BottomBar } from './hud/BottomBar'
import { LogDrawer } from './hud/LogDrawer'
import { MobileTabBar } from './hud/MobileTabBar'
import { HoloCanvas } from './three/HoloCanvas'

function App() {
  const mobileView = useForge((s) => s.mobileView)
  useEffect(() => {
    const { init, loadProject } = useForge.getState()
    const sample = new URLSearchParams(window.location.search).get('sample')
    if (sample) {
      // dev-only: no backend needed. ?sample=1 | running | partial
      useForge.setState({ health: { mock: false, cad_available: true } })
      const p = sample === 'running' ? sampleRunning : sample === 'partial' ? samplePartial : sampleProject
      loadProject(p, sampleLog(p))
      return
    }
    void init()
  }, [])

  return (
    <div className="app" data-mview={mobileView}>
      <div className="area-top"><TopBar /></div>
      <div className="area-left">
        <MissionPanel />
        <PipelineTracker />
        <ProjectList />
      </div>
      <div className="area-center"><HoloCanvas /><LogDrawer /></div>
      <div className="area-right"><InfoPanel /></div>
      <div className="area-bottom"><BottomBar /></div>
      <div className="area-tabs"><MobileTabBar /></div>
    </div>
  )
}

export default App
