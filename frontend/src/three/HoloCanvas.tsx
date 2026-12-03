import { useEffect, useMemo, useRef } from 'react'
import { Canvas, useFrame, useThree } from '@react-three/fiber'
import { OrbitControls } from '@react-three/drei'
import { Bloom, EffectComposer, Vignette } from '@react-three/postprocessing'
import { MathUtils } from 'three'
import type { Vector3 } from 'three'
import { useForge } from '../store'
import { Brackets } from '../hud/Panel'
import { HoloGrid } from './HoloGrid'
import { PartMesh } from './PartMesh'
import { Wire } from './Wire'
import { Enclosure } from './Enclosure'
import { assemblyCenter, benchLevel } from './explode'

function SceneContents() {
  const project = useForge((s) => s.project)
  const showEnclosure = useForge((s) => s.showEnclosure)
  const autoRotate = useForge((s) => s.autoRotate)
  const factor = useRef(0)

  // smoothly follow the explode slider so parts and wires move together
  const prev = useRef(0)
  const controls = useThree((st) => st.controls) as { target: Vector3 } | null
  useFrame(({ camera }, dt) => {
    factor.current = MathUtils.damp(factor.current, useForge.getState().explode, 5, dt)
    // dolly out as the assembly explodes so everything stays in frame (keeps the user's own zoom)
    const ratio = (1 + 0.5 * factor.current) / (1 + 0.5 * prev.current)
    if (controls && Math.abs(ratio - 1) > 1e-5) {
      camera.position.sub(controls.target).multiplyScalar(ratio).add(controls.target)
    }
    prev.current = factor.current
  })

  const parts = useMemo(() => project?.scene?.parts ?? [], [project?.scene])
  const wires = useMemo(() => project?.scene?.wires ?? [], [project?.scene])
  const partMap = useMemo(() => new Map(parts.map((p) => [p.id, p])), [parts])
  const center = useMemo(() => assemblyCenter(parts), [parts])
  const y = useMemo(() => benchLevel(parts), [parts])
  const info = useMemo(
    () => new Map((project?.design?.components ?? []).map((c) => [c.id, { name: c.name, role: c.role }])),
    [project?.design],
  )

  return (
    <>
      <color attach="background" args={['#02060c']} />
      <ambientLight intensity={0.4} />
      <HoloGrid y={y} />
      {parts.map((p) => (
        <PartMesh key={`${project?.id}-${p.id}`} part={p} center={center} factor={factor} info={info.get(p.id)} />
      ))}
      {wires.map((w, i) => (
        <Wire key={`${project?.id}-${i}`} wire={w} index={i} parts={partMap} center={center} factor={factor} />
      ))}
      {showEnclosure && parts.length > 0 && <Enclosure url={project?.cad?.glb_url} center={center} />}
      <OrbitControls
        makeDefault
        autoRotate={autoRotate}
        autoRotateSpeed={0.6}
        enableDamping
        dampingFactor={0.08}
        minDistance={1.2}
        maxDistance={9}
        maxPolarAngle={Math.PI * 0.495}
        target={[0, 0.15, 0]}
      />
      <EffectComposer multisampling={4}>
        <Bloom intensity={1.2} luminanceThreshold={0.1} luminanceSmoothing={0.85} mipmapBlur radius={0.75} />
        <Vignette offset={0.3} darkness={0.7} />
      </EffectComposer>
    </>
  )
}

export function HoloCanvas() {
  const project = useForge((s) => s.project)
  const selectPart = useForge((s) => s.selectPart)
  const hasScene = (project?.scene?.parts?.length ?? 0) > 0
  const sceneState = project?.stages?.scene?.state
  const loading = project?.status === 'running' && !hasScene

  // reset cursor if component unmounts while hovering
  useEffect(() => () => void (document.body.style.cursor = ''), [])

  return (
    <div className="holo-wrap brackets">
      <Brackets />
      <Canvas
        dpr={[1, 2]}
        flat
        camera={{ position: [2.2, 1.6, 2.2], fov: 40, near: 0.05, far: 100 }}
        gl={{ antialias: false, powerPreference: 'high-performance' }}
        onPointerMissed={() => selectPart(null)}
      >
        <SceneContents />
      </Canvas>
      <div className="holo-overlay" />
      <div className="holo-hint">HOLOGRAPHIC BENCH · DRAG TO ORBIT · SCROLL TO ZOOM</div>
      {!hasScene && (
        <div className="holo-empty">
          {!project ? (
            <>
              <h2>AWAITING MISSION</h2>
              <p>Describe what you want to build and press FORGE.</p>
            </>
          ) : loading ? (
            <>
              <h2>CONSTRUCTING…</h2>
              <p>The 3D scene appears once the design is laid out.</p>
            </>
          ) : (
            <>
              <h2>NO SCENE</h2>
              <p>{sceneState === 'error' || sceneState === 'skipped' ? `Scene stage ${sceneState}: ${project.stages.scene?.message ?? ''}` : 'This project has no 3D scene data.'}</p>
            </>
          )}
        </div>
      )}
    </div>
  )
}
