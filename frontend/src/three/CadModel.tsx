import { Component, useEffect, useMemo } from 'react'
import type { ReactNode } from 'react'
import { useFrame } from '@react-three/fiber'
import { useGLTF } from '@react-three/drei'
import { Color, EdgesGeometry, LineBasicMaterial, LineSegments } from 'three'
import type { Mesh } from 'three'
import { useHoloMaterial, HINT_COLORS } from './HoloMaterial'
import { MM } from './explode'
import { holoize, realify } from './cadMaterials'
import type { ColorHint, RenderMode } from '../types'

interface Props {
  url: string
  mode: RenderMode
  selected?: boolean
  dim?: boolean
  hot?: boolean
  colorHint: ColorHint
}

/** A resolved real CAD model (GLB in mm, Y-up, centred on its bbox centre). */
export function CadModel({ url, mode, selected, dim, hot, colorHint }: Props) {
  const { scene } = useGLTF(url)
  const hex = HINT_COLORS[colorHint] ?? HINT_COLORS.cyan
  const holo = useHoloMaterial(hex, 0.2)
  const edgeMat = useMemo(() => new LineBasicMaterial({ transparent: true, opacity: 0.9, toneMapped: false }), [])
  useEffect(() => () => edgeMat.dispose(), [edgeMat])
  useEffect(() => {
    edgeMat.color.set(hex).multiplyScalar(hot ? 3 : 1.7)
  }, [edgeMat, hex, hot])

  const real = mode === 'real'
  const obj = useMemo(() => {
    if (real) return realify(scene)
    const clone = holoize(scene, holo)
    const meshes: Mesh[] = []
    clone.traverse((o) => {
      if ((o as Mesh).isMesh) meshes.push(o as Mesh)
    })
    for (const m of meshes) m.add(new LineSegments(new EdgesGeometry(m.geometry, 30), edgeMat))
    return clone
  }, [scene, real, holo, edgeMat])

  // realistic: dim fades the part, selection adds a cyan emissive glow (as the procedural models do)
  useEffect(() => {
    if (!real) return
    obj.traverse((o) => {
      const m = (o as Mesh).isMesh ? ((o as Mesh).material as unknown as { emissive?: Color; emissiveIntensity: number; transparent: boolean; opacity: number; depthWrite: boolean }) : null
      if (!m) return
      if (m.emissive) {
        m.emissive.set(selected ? '#3fd8ff' : '#000000')
        m.emissiveIntensity = selected ? 0.35 : 1
      }
      m.transparent = !!dim || m.opacity < 1
      if (dim) {
        m.opacity = 0.3
        m.depthWrite = false
      }
    })
  }, [obj, real, selected, dim])

  useFrame(() => {
    holo.uDim = dim ? 1 : 0
    holo.uHighlight = hot || selected ? 1 : 0
  })

  return (
    <group scale={MM}>
      <primitive object={obj} />
    </group>
  )
}

/** A GLB that 404s or fails to parse must not take the canvas down: fall back to the procedural look. */
export class CadBoundary extends Component<{ children: ReactNode; fallback?: ReactNode }, { failed: boolean }> {
  state = { failed: false }
  static getDerivedStateFromError() {
    return { failed: true }
  }
  componentDidCatch(err: unknown) {
    console.warn('[forge] CAD model failed to load', err)
  }
  render() {
    return this.state.failed ? (this.props.fallback ?? null) : this.props.children
  }
}
