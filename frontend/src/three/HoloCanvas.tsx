import { useEffect, useMemo, useRef, useState } from 'react'
import { Canvas, useFrame, useThree } from '@react-three/fiber'
import { OrbitControls } from '@react-three/drei'
import { Bloom, EffectComposer, Vignette } from '@react-three/postprocessing'
import { MathUtils, Vector3 } from 'three'
import type { PerspectiveCamera } from 'three'
import { useForge } from '../store'
import { Brackets } from '../hud/Panel'
import { HoloGrid } from './HoloGrid'
import { PartMesh } from './PartMesh'
import { Wire } from './Wire'
import { Enclosure } from './Enclosure'
import { assemblyCenter, benchLevel, fitDistance, sceneBounds } from './explode'
import type { Sphere } from './explode'

function SceneContents() {
  const project = useForge((s) => s.project)
  const showEnclosure = useForge((s) => s.showEnclosure)
  const autoRotate = useForge((s) => s.autoRotate)
  const explodeTarget = useForge((s) => s.explode)
  const factor = useRef(0)
  const [encBounds, setEncBounds] = useState<Sphere | null>(null)

  const camera = useThree((st) => st.camera)
  const size = useThree((st) => st.size)
  const controls = useThree((st) => st.controls) as {
    target: Vector3
    minDistance: number
    maxDistance: number
    addEventListener: (t: 'start', f: () => void) => void
    removeEventListener: (t: 'start', f: () => void) => void
  } | null
  const fit = useRef<{ target: Vector3; dist: number; active: boolean } | null>(null)

  useFrame(({ camera }, dt) => {
    // smoothly follow the explode slider so parts and wires move together
    factor.current = MathUtils.damp(factor.current, useForge.getState().explode, 5, dt)
    // glide to the auto-fit framing until reached or the user grabs the camera
    const f = fit.current
    if (!controls || !f || !f.active) return
    const off = camera.position.clone().sub(controls.target)
    const d = off.length() || 1
    const nd = MathUtils.damp(d, f.dist, 4, dt)
    controls.target.x = MathUtils.damp(controls.target.x, f.target.x, 4, dt)
    controls.target.y = MathUtils.damp(controls.target.y, f.target.y, 4, dt)
    controls.target.z = MathUtils.damp(controls.target.z, f.target.z, 4, dt)
    camera.position.copy(controls.target).add(off.multiplyScalar(nd / d))
    if (Math.abs(nd - f.dist) < 0.002 && controls.target.distanceTo(f.target) < 0.002) f.active = false
  })

  // stop auto-fitting as soon as the user orbits/zooms manually
  useEffect(() => {
    if (!controls) return
    const stop = () => {
      if (fit.current) fit.current.active = false
    }
    controls.addEventListener('start', stop)
    return () => controls.removeEventListener('start', stop)
  }, [controls])

  const parts = useMemo(() => project?.scene?.parts ?? [], [project?.scene])
  const wires = useMemo(() => project?.scene?.wires ?? [], [project?.scene])
  const partMap = useMemo(() => new Map(parts.map((p) => [p.id, p])), [parts])
  const center = useMemo(() => assemblyCenter(parts), [parts])
  const y = useMemo(() => benchLevel(parts), [parts])
  const enclosureOn = showEnclosure && parts.length > 0 && !!project?.cad?.glb_url
  const enc = enclosureOn ? encBounds : null
  // largest footprints keep their label in the assembled view; the rest appear on hover or when exploded
  const labelMeta = useMemo(() => {
    const ranked = [...parts].sort((a, b) => b.size_mm[0] * b.size_mm[2] - a.size_mm[0] * a.size_mm[2])
    const major = new Set(ranked.slice(0, 5).map((p) => p.id))
    return new Map(parts.map((p, i) => [p.id, { major: major.has(p.id) || parts.length <= 6, slot: i % 3 }]))
  }, [parts])

  // re-fit when the explode target, project, parts or enclosure change (not on every frame)
  useEffect(() => {
    if (!controls) return
    const b = sceneBounds(parts, center, explodeTarget, enc ? [enc] : [])
    if (!b) return
    const dist = MathUtils.clamp(fitDistance(b.radius, (camera as PerspectiveCamera).fov, size.width / Math.max(size.height, 1)), controls.minDistance, controls.maxDistance)
    fit.current = { target: new Vector3(...b.center), dist, active: true }
  }, [controls, camera, size.width, size.height, parts, center, explodeTarget, enc, project?.id])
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
        <PartMesh key={`${project?.id}-${p.id}`} part={p} center={center} factor={factor} info={info.get(p.id)} major={labelMeta.get(p.id)?.major} slot={labelMeta.get(p.id)?.slot} />
      ))}
      {wires.map((w, i) => (
        <Wire key={`${project?.id}-${i}`} wire={w} index={i} parts={partMap} center={center} factor={factor} />
      ))}
      {enclosureOn && <Enclosure url={project?.cad?.glb_url} parts={parts} onBounds={setEncBounds} />}
      <OrbitControls
        makeDefault
        autoRotate={autoRotate}
        autoRotateSpeed={0.6}
        enableDamping
        dampingFactor={0.08}
        minDistance={1.2}
        maxDistance={20}
        maxPolarAngle={Math.PI * 0.495}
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
