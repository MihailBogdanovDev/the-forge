import { useEffect, useMemo, useRef } from 'react'
import { useFrame } from '@react-three/fiber'
import { BufferGeometry, CatmullRomCurve3, Color, TubeGeometry, Vector3 } from 'three'
import type { Mesh } from 'three'
import type { SceneWire, ScenePart, Signal } from '../types'
import { useForge } from '../store'
import { anim } from './anim'
import { pinAt } from './assembly'
import { REAL_WIRE_COLORS } from './materials'

export const SIGNAL_COLORS: Record<Signal, string> = {
  power: '#ff5d6c',
  ground: '#6b7b8c',
  data: '#3fd8ff',
  i2c: '#3fd8ff',
  spi: '#3fd8ff',
  uart: '#3fd8ff',
  analog: '#5dffa8',
  pwm: '#ffb347',
  other: '#b18cff',
}

// swapped for the real tube on the first frame (keeps React from resetting the geometry on re-render)
const PLACEHOLDER = new BufferGeometry()

interface Props {
  wire: SceneWire
  index: number
  parts: Map<string, ScenePart>
}

export function Wire({ wire, index, parts }: Props) {
  const tube = useRef<Mesh>(null)
  const packet = useRef<Mesh>(null)
  const curve = useRef<CatmullRomCurve3 | null>(null)
  const last = useRef<number[] | null>(null)
  const a = parts.get(wire.from_part)
  const b = parts.get(wire.to_part)
  const real = useForge((s) => s.renderMode === 'real')
  const color = SIGNAL_COLORS[wire.signal] ?? SIGNAL_COLORS.other
  const realColor = REAL_WIRE_COLORS[wire.signal] ?? REAL_WIRE_COLORS.other
  const bright = useMemo(() => new Color(color).multiplyScalar(2.4), [color])
  const packetColor = useMemo(() => new Color(color).multiplyScalar(5), [color])
  const isGround = wire.signal === 'ground'

  useEffect(() => {
    last.current = null // force rebuild when parts change
  }, [a, b, real])
  useEffect(() => () => tube.current?.geometry.dispose(), [])

  useFrame(({ clock }) => {
    if (!a || !b || !tube.current) return
    const pa = anim.pose(a.id)
    const pb = anim.pose(b.id)
    if (!pa || !pb) return
    const q0 = pinAt(a, wire.from_pin, pa)
    const q1 = pinAt(b, wire.to_pin, pb)
    const prev = last.current
    const moved = !prev || Math.abs(q0[0] - prev[0]) + Math.abs(q0[1] - prev[1]) + Math.abs(q0[2] - prev[2]) + Math.abs(q1[0] - prev[3]) + Math.abs(q1[1] - prev[4]) + Math.abs(q1[2] - prev[5]) > 1e-5
    if (moved) {
      last.current = [...q0, ...q1]
      const p0 = new Vector3(...q0)
      const p1 = new Vector3(...q1)
      const dist = p0.distanceTo(p1)
      // arc above the straight line; stagger heights so parallel wires do not overlap
      const lift = 0.05 + dist * 0.28 + (index % 4) * 0.025
      const up = new Vector3(0, 1, 0)
      const pts = [
        p0,
        p0.clone().lerp(p1, 0.22).addScaledVector(up, lift * 0.75),
        p0.clone().lerp(p1, 0.5).addScaledVector(up, lift),
        p0.clone().lerp(p1, 0.78).addScaledVector(up, lift * 0.75),
        p1,
      ]
      const c = new CatmullRomCurve3(pts, false, 'catmullrom', 0.5)
      curve.current = c
      const old = tube.current.geometry
      tube.current.geometry = new TubeGeometry(c, 48, real ? 0.0055 : 0.0045, real ? 8 : 6, false)
      old.dispose()
    }
    if (packet.current && curve.current && !isGround && !real) {
      const t = (clock.elapsedTime * 0.28 + index * 0.37) % 1
      packet.current.position.copy(curve.current.getPointAt(t))
    }
  })

  if (!a || !b) return null
  return (
    <group>
      <mesh ref={tube} frustumCulled={false} geometry={PLACEHOLDER} castShadow={real}>
        {real ? (
          <meshStandardMaterial color={realColor} roughness={0.55} metalness={0} />
        ) : (
          <meshBasicMaterial color={bright} toneMapped={false} transparent opacity={0.95} />
        )}
      </mesh>
      {!isGround && !real && (
        <mesh ref={packet} frustumCulled={false}>
          <sphereGeometry args={[0.013, 10, 10]} />
          <meshBasicMaterial color={packetColor} toneMapped={false} />
        </mesh>
      )}
    </group>
  )
}
