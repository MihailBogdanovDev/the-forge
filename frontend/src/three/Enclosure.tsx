import { Component, Suspense, useEffect, useMemo, useRef } from 'react'
import type { ReactNode } from 'react'
import { useFrame } from '@react-three/fiber'
import { useGLTF } from '@react-three/drei'
import { Box3, Color, EdgesGeometry, LineBasicMaterial, LineSegments, Mesh, Vector3 } from 'three'
import type { Group, Object3D } from 'three'
import { HINT_COLORS, useHoloMaterial } from './HoloMaterial'
import { MM, enclosurePlacement } from './explode'
import type { Sphere } from './explode'
import { PartLabel } from './PartLabel'
import { useForge } from '../store'
import { enclosureMaterial } from './materials'
import type { ScenePart, Vec3 } from '../types'

class Boundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false }
  static getDerivedStateFromError() {
    return { failed: true }
  }
  componentDidCatch(err: unknown) {
    console.warn('[forge] enclosure failed to load', err)
  }
  render() {
    return this.state.failed ? null : this.props.children
  }
}

function GhostModel({ url, parts, onBounds }: { url: string; parts: ScenePart[]; onBounds: (s: Sphere | null) => void }) {
  const { scene } = useGLTF(url)
  const real = useForge((s) => s.renderMode === 'real')
  const xray = useForge((s) => s.xray)
  const spin = useRef<Group>(null)
  const mat = useHoloMaterial(HINT_COLORS.cyan, 0.17)
  const edgeMat = useMemo(
    () => new LineBasicMaterial({ color: new Color(HINT_COLORS.cyan).multiplyScalar(2.2), transparent: true, opacity: 0.95, toneMapped: false }),
    [],
  )
  const { obj, inner, size, unit } = useMemo(() => {
    const clone: Object3D = scene.clone(true)
    const meshes: Mesh[] = []
    clone.traverse((o) => {
      if ((o as Mesh).isMesh) meshes.push(o as Mesh)
    })
    for (const m of meshes) {
      if (real) {
        m.material = enclosureMaterial(xray)
        m.castShadow = !xray
        m.receiveShadow = true
      } else {
        m.material = mat
        m.add(new LineSegments(new EdgesGeometry(m.geometry, 30), edgeMat))
      }
    }
    const box = new Box3().setFromObject(clone)
    const c = box.getCenter(new Vector3())
    const sz = box.getSize(new Vector3())
    // glTF is metres by spec (build123d exports that way); treat tiny extents as metres, otherwise as mm
    const u = Math.max(sz.x, sz.y, sz.z) < 5 ? 1000 : 1
    return { obj: clone, inner: [-c.x, -c.y, -c.z] as Vec3, size: [sz.x * u * MM, sz.y * u * MM, sz.z * u * MM] as Vec3, unit: u }
  }, [scene, mat, edgeMat, real, xray])

  const pos = useMemo(() => enclosurePlacement(parts, size), [parts, size])
  const radius = Math.hypot(size[0], size[1], size[2]) / 2

  useEffect(() => {
    onBounds({ center: pos, radius })
    return () => onBounds(null)
  }, [pos, radius, onBounds])

  useFrame((_, dt) => {
    if (spin.current) spin.current.rotation.y += dt * 0.25
  })

  return (
    <group position={pos}>
      <group ref={spin} scale={MM * unit}>
        <group position={inner}>
          <primitive object={obj} />
        </group>
      </group>
      <PartLabel text="ENCLOSURE · 3D PRINT" sub="" color={HINT_COLORS.cyan} hot={false} y={size[1] / 2 + 0.1} anchorY={size[1] / 2} visibility={() => 1} />
    </group>
  )
}

/** Hologram of the AI-generated enclosure, parked beside the bench. Renders nothing if there is no GLB or it fails to load. */
export function Enclosure({
  url,
  parts,
  onBounds,
}: {
  url: string | null | undefined
  parts: ScenePart[]
  onBounds: (s: Sphere | null) => void
}) {
  if (!url) return null
  return (
    <Boundary>
      <Suspense fallback={null}>
        <GhostModel url={url} parts={parts} onBounds={onBounds} />
      </Suspense>
    </Boundary>
  )
}
