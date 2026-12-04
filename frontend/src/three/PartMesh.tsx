import { Suspense, useMemo, useRef } from 'react'
import { useFrame } from '@react-three/fiber'
import { Edges } from '@react-three/drei'
import { Color, MathUtils, MeshBasicMaterial } from 'three'
import type { Group } from 'three'
import { useForge } from '../store'
import type { ScenePart, Vec3 } from '../types'
import { anim } from './anim'
import { HINT_COLORS, useHoloMaterial } from './HoloMaterial'
import { MM } from './explode'
import { materialFor, roleForShape } from './materials'
import { modelFor, refineModelKey } from './models'
import { CadBoundary, CadModel } from './CadModel'
import { modelSourceFor } from './cadMaterials'
import { PartLabel } from './PartLabel'

export interface PartInfo {
  name?: string
  role?: string
}

interface Props {
  part: ScenePart
  info?: PartInfo
  /** v1 label priority: true = label shown even when not exploded/hovered */
  major?: boolean
  /** stagger slot 0..2 to separate neighbouring labels vertically */
  slot?: number
}

// invisible but raycastable: merged models are thin, the box makes hovering forgiving
const HIT = new MeshBasicMaterial({ colorWrite: false, depthWrite: false })

export function PartMesh({ part, info, major = true, slot = 0 }: Props) {
  const posGroup = useRef<Group>(null)
  const rotGroup = useRef<Group>(null)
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
  const assets = useForge((s) => s.project?.models)
  const asset = assets?.parts?.[part.id]
  const cadUrl = modelSourceFor(part, assets) === 'cad' ? asset?.glb_url : null
  const Model = useMemo(() => {
    if (!part.model) return null
    return modelFor(refineModelKey(part.model, part.shape, part.label), part.shape)
  }, [part.model, part.shape, part.label])
  // v1 parts (no model key) keep the original single-primitive look with its animated hologram shader
  const meshMat = real ? materialFor(roleForShape(part.shape), 'real', part.color_hint, { selected, dim: dimmed }) : mat
  const metal = real ? materialFor('metal', 'real', part.color_hint) : null
  const edgeColor = new Color(hex).multiplyScalar(hot ? 3 : 1.7)

  const hitSize = asset?.glb_url && asset.bbox_mm?.length === 3 ? asset.bbox_mm : part.size_mm
  const [w, h, d] = hitSize.map((v) => Math.max(v, 0.5) * MM) as Vec3

  useFrame((_, dt) => {
    const pose = anim.pose(part.id)
    if (pose) {
      posGroup.current?.position.set(pose.position[0], pose.position[1], pose.position[2])
      rotGroup.current?.rotation.set(pose.rotation[0], pose.rotation[1], pose.rotation[2])
    }
    hl.current = MathUtils.damp(hl.current, hot ? 1 : 0, 8, dt)
    dim.current = MathUtils.damp(dim.current, dimmed ? 1 : 0, 6, dt)
    mat.uHighlight = hl.current
    mat.uDim = dim.current
  })

  const modelEl = Model ? (
    <Model size={part.size_mm} colorHint={part.color_hint} mode={mode} selected={real ? selected : hot} dim={dimmed || (!real && !!part.is_context && !hot)} hot={hot} />
  ) : null

  const handlers = {
    onPointerOver: (e: { stopPropagation: () => void }) => {
      e.stopPropagation()
      hoverPart(part.id)
      document.body.style.cursor = 'pointer'
    },
    onPointerOut: () => {
      hoverPart(null)
      document.body.style.cursor = ''
    },
    onClick: (e: { stopPropagation: () => void }) => {
      e.stopPropagation()
      selectPart(part.id)
    },
  }

  return (
    <group ref={posGroup}>
      <group ref={rotGroup} {...handlers}>
        {cadUrl ? (
          <>
            <CadBoundary fallback={modelEl}>
              <Suspense fallback={modelEl}>
                <CadModel url={cadUrl} mode={mode} selected={real ? selected : hot} dim={dimmed || (!real && !!part.is_context && !hot)} hot={hot} colorHint={part.color_hint} />
              </Suspense>
            </CadBoundary>
            <mesh material={HIT}>
              <boxGeometry args={[w, h, d]} />
            </mesh>
          </>
        ) : Model ? (
          <>
            <Model size={part.size_mm} colorHint={part.color_hint} mode={mode} selected={real ? selected : hot} dim={dimmed || (!real && !!part.is_context && !hot)} hot={hot} />
            <mesh material={HIT}>
              <boxGeometry args={[w, h, d]} />
            </mesh>
          </>
        ) : (
          <mesh material={meshMat} castShadow={real} receiveShadow={real}>
            {part.shape === 'cylinder' ? (
              <cylinderGeometry args={[Math.min(w, d) / 2, Math.min(w, d) / 2, h, 40]} />
            ) : (
              <boxGeometry args={[w, h, d]} />
            )}
            {!real && <Edges threshold={part.shape === 'cylinder' ? 25 : 15} color={edgeColor} lineWidth={selected ? 2.5 : 1.4} toneMapped={false} />}
          </mesh>
        )}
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
          let base: number
          if (anim.assembly && anim.s < 0.15) {
            // assembled: only the case, lid-mounted parts and external parts/props carry labels
            base = part.is_context || part.mount === 'lid' ? 1 : 0
          } else if (anim.assembly) base = major && !part.is_context ? 1 : 0
          else base = major || anim.s > 0.4 ? 1 : 0
          return dimmed ? base * 0.3 : base
        }}
      />
    </group>
  )
}
