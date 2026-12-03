import { Component, Suspense, useMemo } from 'react'
import type { ReactNode } from 'react'
import { useGLTF } from '@react-three/drei'
import { Box3, Color, EdgesGeometry, LineBasicMaterial, LineSegments, Mesh, Vector3 } from 'three'
import type { Object3D } from 'three'
import { HINT_COLORS, useHoloMaterial } from './HoloMaterial'
import { MM } from './explode'
import type { Vec3 } from '../types'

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

function GhostModel({ url, center }: { url: string; center: Vec3 }) {
  const { scene } = useGLTF(url)
  const mat = useHoloMaterial(HINT_COLORS.cyan, 0.07)
  const edgeMat = useMemo(
    () => new LineBasicMaterial({ color: new Color(HINT_COLORS.cyan).multiplyScalar(1.4), transparent: true, opacity: 0.7, toneMapped: false }),
    [],
  )
  const { obj, offset } = useMemo(() => {
    const clone: Object3D = scene.clone(true)
    const meshes: Mesh[] = []
    clone.traverse((o) => {
      if ((o as Mesh).isMesh) meshes.push(o as Mesh)
    })
    for (const m of meshes) {
      m.material = mat
      m.add(new LineSegments(new EdgesGeometry(m.geometry, 30), edgeMat))
    }
    const box = new Box3().setFromObject(clone)
    const c = box.getCenter(new Vector3())
    return { obj: clone, offset: [-c.x * MM + center[0], -c.y * MM + center[1], -c.z * MM + center[2]] as Vec3 }
  }, [scene, mat, edgeMat, center])
  return (
    <group position={offset} scale={MM}>
      <primitive object={obj} />
    </group>
  )
}

/** Ghost wireframe of the AI-generated enclosure. Renders nothing if there is no GLB or it fails to load. */
export function Enclosure({ url, center }: { url: string | null | undefined; center: Vec3 }) {
  if (!url) return null
  return (
    <Boundary>
      <Suspense fallback={null}>
        <GhostModel url={url} center={center} />
      </Suspense>
    </Boundary>
  )
}
