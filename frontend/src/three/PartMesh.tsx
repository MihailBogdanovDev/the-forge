import { useRef } from 'react'
import type { RefObject } from 'react'
import { useFrame } from '@react-three/fiber'
import { Edges } from '@react-three/drei'
import { Color, MathUtils } from 'three'
import type { Group } from 'three'
import { useForge } from '../store'
import type { ScenePart, Vec3 } from '../types'
import { HINT_COLORS, useHoloMaterial } from './HoloMaterial'
import { MM, explodedPosition } from './explode'
import { materialFor, roleForShape } from './materials'
import { PartLabel } from './PartLabel'

export interface PartInfo {
  name?: string
  role?: string
}

interface Props {
  part: ScenePart
  center: Vec3
  factor: RefObject<number>
  info?: PartInfo
  /** assembled-view label priority: true = label shown even when not exploded/hovered */
  major?: boolean
  /** stagger slot 0..2 to separate neighbouring labels vertically */
  slot?: number
}

export function PartMesh({ part, center, factor, info, major = true, slot = 0 }: Props) {
  const group = useRef<Group>(null)
  const hl = useRef(0)
  const dim = useRef(0)
  const selectPart = useForge((s) => s.selectPart)
  const hoverPart = useForge((s) => s.hoverPart)
  const hot = useForge((s) => s.hoveredPartId === part.id || s.selectedPartId === part.id)
  const selected = useForge((s) => s.selectedPartId === part.id)
  const dimmed = useForge((s) => s.selectedPartId != null && s.selectedPartId !== part.id)

  const hex = HINT_COLORS[part.color_hint] ?? HINT_COLORS.cyan
  const mode = useForge((s) => s.renderMode)
  const real = mode === 'real'
  const mat = useHoloMaterial(hex, part.shape === 'board' ? 0.26 : 0.2)
  // hologram keeps its per-part animated shader (highlight/dim fade); realistic mode goes through materialFor
  const meshMat = real ? materialFor(roleForShape(part.shape), 'real', part.color_hint, { selected, dim: dimmed }) : mat
  const metal = real ? materialFor('metal', 'real', part.color_hint) : null
  const edgeColor = new Color(hex).multiplyScalar(hot ? 3 : 1.7)

  const [w, h, d] = part.size_mm.map((v) => Math.max(v, 0.5) * MM) as Vec3
  const rot = (part.rotation_deg ?? [0, 0, 0]).map((v) => (v * Math.PI) / 180) as Vec3

  useFrame((_, dt) => {
    if (group.current) {
      const p = explodedPosition(part, center, factor.current ?? 0)
      group.current.position.set(p[0], p[1], p[2])
    }
    hl.current = MathUtils.damp(hl.current, hot ? 1 : 0, 8, dt)
    dim.current = MathUtils.damp(dim.current, dimmed ? 1 : 0, 6, dt)
    mat.uHighlight = hl.current
    mat.uDim = dim.current
  })

  return (
    <group ref={group}>
      <group rotation={rot}>
        <mesh
          material={meshMat}
          castShadow={real}
          receiveShadow={real}
          onPointerOver={(e) => {
            e.stopPropagation()
            hoverPart(part.id)
            document.body.style.cursor = 'pointer'
          }}
          onPointerOut={() => {
            hoverPart(null)
            document.body.style.cursor = ''
          }}
          onClick={(e) => {
            e.stopPropagation()
            selectPart(part.id)
          }}
        >
          {part.shape === 'cylinder' ? (
            <cylinderGeometry args={[Math.min(w, d) / 2, Math.min(w, d) / 2, h, 40]} />
          ) : (
            <boxGeometry args={[w, h, d]} />
          )}
          {!real && <Edges threshold={part.shape === 'cylinder' ? 25 : 15} color={edgeColor} lineWidth={selected ? 2.5 : 1.4} toneMapped={false} />}
        </mesh>
        {/* pins */}
        {(part.pins ?? []).map((pin) => (
          <mesh key={pin.name} position={[pin.offset_mm[0] * MM, pin.offset_mm[1] * MM, pin.offset_mm[2] * MM]}>
            <sphereGeometry args={[real ? 0.007 : 0.011, 10, 10]} />
            {metal ? <primitive object={metal} attach="material" /> : <meshBasicMaterial color={new Color(hex).multiplyScalar(2.4)} toneMapped={false} />}
          </mesh>
        ))}
      </group>
      <PartLabel
        text={part.label}
        sub={`${info?.role ?? info?.name ?? ''}${info?.role || info?.name ? ' · ' : ''}${part.size_mm.map((v) => Math.round(v)).join('x')} mm`}
        color={hex}
        hot={hot}
        y={h / 2 + 0.08 + slot * 0.07}
        anchorY={h / 2}
        visibility={() => {
          if (hot) return 1
          const exploded = (factor.current ?? 0) > 0.4
          const base = major || exploded ? 1 : 0
          return dimmed ? base * 0.3 : base
        }}
      />
    </group>
  )
}
