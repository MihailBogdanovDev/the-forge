import { useEffect, useMemo, useRef } from 'react'
import type { RefObject } from 'react'
import { useFrame } from '@react-three/fiber'
import { BufferGeometry, CatmullRomCurve3, Color, TubeGeometry, Vector3 } from 'three'
import type { Mesh } from 'three'
import type { SceneWire, ScenePart, Signal, Vec3 } from '../types'
import { useForge } from '../store'
import { pinWorldPosition } from './explode'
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
  center: Vec3
  factor: RefObject<number>
}

export function Wire({ wire, index, parts, center, factor }: Props) {
  const tube = useRef<Mesh>(null)
  const packet = useRef<Mesh>(null)
  const curve = useRef<CatmullRomCurve3 | null>(null)
  const last = useRef(Number.NaN)
  const a = parts.get(wire.from_part)
  const b = parts.get(wire.to_part)
  const real = useForge((s) => s.renderMode === 'real')
  const color = SIGNAL_COLORS[wire.signal] ?? SIGNAL_COLORS.other
  const realColor = REAL_WIRE_COLORS[wire.signal] ?? REAL_WIRE_COLORS.other
  const bright = useMemo(() => new Color(color).multiplyScalar(2.4), [color])
  const packetColor = useMemo(() => new Color(color).multiplyScalar(5), [color])
  const isGround = wire.signal === 'ground'

  useEffect(() => {
    last.current = Number.NaN // force rebuild when parts change
  }, [a, b, real])
  useEffect(() => () => tube.current?.geometry.dispose(), [])

  useFrame(({ clock }) => {
    if (!a || !b || !tube.current) return
    const f = factor.current ?? 0
    if (Number.isNaN(last.current) || Math.abs(f - last.current) > 1e-4) {
      last.current = f
      const p0 = new Vector3(...pinWorldPosition(a, wire.from_pin, center, f))
      const p1 = new Vector3(...pinWorldPosition(b, wire.to_pin, center, f))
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
