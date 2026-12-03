import { useRef } from 'react'
import { useFrame } from '@react-three/fiber'
import { ContactShadows, Grid, Line, Sparkles } from '@react-three/drei'
import { useForge } from '../store'
import type { Group } from 'three'

function circle(r: number, n = 128): [number, number, number][] {
  return Array.from({ length: n + 1 }, (_, i) => {
    const t = (i / n) * Math.PI * 2
    return [Math.cos(t) * r, 0, Math.sin(t) * r]
  })
}

const RINGS = [
  { r: 1.15, c: '#3fd8ff', w: 1.2, dash: false, o: 0.5, speed: 0 },
  { r: 1.5, c: '#3fd8ff', w: 1, dash: true, o: 0.45, speed: 0.04 },
  { r: 2.0, c: '#3fd8ff', w: 1, dash: true, o: 0.3, speed: -0.025 },
]

/** Holographic bench: fading grid, HUD rings and drifting motes. */
export function HoloGrid({ y }: { y: number }) {
  const real = useForge((s) => s.renderMode === 'real')
  if (real) return <StudioFloor y={y} />
  return <HoloGridInner y={y} />
}

/** Realistic mode: neutral dark studio floor, faint grid, contact shadows. */
function StudioFloor({ y }: { y: number }) {
  return (
    <group position={[0, y, 0]}>
      <mesh rotation-x={-Math.PI / 2} position={[0, -0.002, 0]} receiveShadow>
        <circleGeometry args={[7, 72]} />
        <meshStandardMaterial color="#141a21" roughness={0.85} metalness={0} />
      </mesh>
      <Grid
        args={[20, 20]}
        cellSize={0.1}
        cellThickness={0.5}
        cellColor="#26323d"
        sectionSize={0.5}
        sectionThickness={0.8}
        sectionColor="#34444f"
        fadeDistance={5}
        fadeStrength={2}
        infiniteGrid
        followCamera={false}
      />
      <ContactShadows position={[0, 0.001, 0]} opacity={0.55} scale={6} blur={2.4} far={1.2} resolution={1024} color="#000000" />
    </group>
  )
}

function HoloGridInner({ y }: { y: number }) {
  const rings = useRef<Group>(null)
  useFrame((_, dt) => {
    rings.current?.children.forEach((c, i) => {
      c.rotation.y += dt * RINGS[i].speed
    })
  })
  return (
    <group position={[0, y, 0]}>
      <Grid
        args={[20, 20]}
        cellSize={0.1}
        cellThickness={0.6}
        cellColor="#0f6a8a"
        sectionSize={0.5}
        sectionThickness={1.2}
        sectionColor="#3fd8ff"
        fadeDistance={7}
        fadeStrength={1.6}
        infiniteGrid
        followCamera={false}
      />
      <group ref={rings} position={[0, 0.002, 0]}>
        {RINGS.map((r, i) => (
          <group key={i}>
            <Line
              points={circle(r.r)}
              color={r.c}
              lineWidth={r.w}
              transparent
              opacity={r.o}
              dashed={r.dash}
              dashSize={0.06}
              gapSize={0.05}
              toneMapped={false}
            />
          </group>
        ))}
      </group>
      <Sparkles count={50} scale={[4, 2.4, 4]} position={[0, 1.1, 0]} size={2.2} speed={0.25} opacity={0.5} color="#3fd8ff" />
    </group>
  )
}
