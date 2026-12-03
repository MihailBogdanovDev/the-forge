import { Component, Suspense, useEffect, useMemo, useRef } from 'react'
import type { ReactNode } from 'react'
import { useFrame } from '@react-three/fiber'
import { useGLTF } from '@react-three/drei'
import { BoxGeometry, Box3, BufferGeometry, Color, CylinderGeometry, EdgesGeometry, LineBasicMaterial, LineSegments, Matrix4, Mesh, MeshBasicMaterial, Vector3 } from 'three'
import type { Group, Object3D } from 'three'
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js'
import { HINT_COLORS, useHoloMaterial } from './HoloMaterial'
import { MM, enclosurePlacement } from './explode'
import type { Sphere } from './explode'
import { anim } from './anim'
import { isAssemblyScene } from './assembly'
import { PartLabel } from './PartLabel'
import { useForge } from '../store'
import { enclosureMaterial } from './materials'
import { DoubleSide, MeshPhysicalMaterial } from 'three'
import type { Cad, Cutout, EnclosureSpec, Scene, ScenePart, Vec3 } from '../types'

class Boundary extends Component<{ children: ReactNode; fallback?: ReactNode }, { failed: boolean }> {
  state = { failed: false }
  static getDerivedStateFromError() {
    return { failed: true }
  }
  componentDidCatch(err: unknown) {
    console.warn('[forge] enclosure failed to load', err)
  }
  render() {
    return this.state.failed ? (this.props.fallback ?? null) : this.props.children
  }
}

// ------------------------------------------------------------------ v1: ghost beside the bench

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

// ------------------------------------------------------------------ v2: base + animated lid around the parts

const frost = new Map<boolean, MeshPhysicalMaterial>()
/** Frosted translucent PLA for the v2 case: clearly see-through so the parts inside read (x-ray: nearly clear). */
function frostedCase(xray: boolean) {
  let m = frost.get(xray)
  if (!m) {
    m = new MeshPhysicalMaterial({ color: '#dfe6ea', roughness: 0.45, metalness: 0, transparent: true, opacity: xray ? 0.08 : 0.26, depthWrite: false, side: DoubleSide })
    frost.set(xray, m)
  }
  return m
}
const realEdge = new LineBasicMaterial({ color: '#e8f0f4', transparent: true, opacity: 0.4 })

/** Material for a case piece: frosted PLA in realistic mode, ghost hologram otherwise. */
function useCaseMaterial() {
  const real = useForge((s) => s.renderMode === 'real')
  const xray = useForge((s) => s.xray)
  const holo = useHoloMaterial(HINT_COLORS.cyan, 0.13)
  const edge = useMemo(
    () => new LineBasicMaterial({ color: new Color(HINT_COLORS.cyan).multiplyScalar(2.0), transparent: true, opacity: 0.9, toneMapped: false }),
    [],
  )
  return { real, xray, holo, edge }
}

/** One GLB piece (base or lid). The file's origin is the base's bottom centre, Y up, metres or mm. */
function GlbPiece({ url }: { url: string }) {
  const { scene } = useGLTF(url)
  const { real, xray, holo, edge } = useCaseMaterial()
  const { obj, scale } = useMemo(() => {
    const clone: Object3D = scene.clone(true)
    const meshes: Mesh[] = []
    clone.traverse((o) => {
      if ((o as Mesh).isMesh) meshes.push(o as Mesh)
    })
    for (const m of meshes) {
      m.material = real ? frostedCase(xray) : holo
      m.add(new LineSegments(new EdgesGeometry(m.geometry, 30), real ? realEdge : edge))
    }
    const sz = new Box3().setFromObject(clone).getSize(new Vector3())
    return { obj: clone, scale: Math.max(sz.x, sz.y, sz.z) < 5 ? 1000 * MM : MM }
  }, [scene, real, xray, holo, edge])
  return (
    <group scale={scale}>
      <primitive object={obj} />
    </group>
  )
}

function Piece({ url, fallback }: { url: string | null | undefined; fallback: ReactNode }) {
  if (!url) return <>{fallback}</>
  return (
    <Boundary fallback={fallback}>
      <Suspense fallback={fallback}>
        <GlbPiece url={url} />
      </Suspense>
    </Boundary>
  )
}

const m4 = new Matrix4()
function put(list: BufferGeometry[], g: BufferGeometry, x: number, y: number, z: number) {
  list.push(g.applyMatrix4(m4.makeTranslation(x, y, z)))
}

/** Open-top tray (floor, four walls, standoffs) in mm, origin at the bottom centre. */
function trayGeometry(spec: EnclosureSpec): BufferGeometry {
  const [W, H, D] = spec.outer_mm
  const t = Math.max(spec.wall_mm, 0.8)
  const bh = H - spec.lid_height_mm
  const g: BufferGeometry[] = []
  put(g, new BoxGeometry(W, t, D), 0, t / 2, 0)
  put(g, new BoxGeometry(W, bh, t), 0, bh / 2, -D / 2 + t / 2)
  put(g, new BoxGeometry(W, bh, t), 0, bh / 2, D / 2 - t / 2)
  put(g, new BoxGeometry(t, bh, D - 2 * t), -W / 2 + t / 2, bh / 2, 0)
  put(g, new BoxGeometry(t, bh, D - 2 * t), W / 2 - t / 2, bh / 2, 0)
  for (const s of spec.standoffs ?? []) {
    const hh = Math.max(s.height_mm, 0.5)
    put(g, new CylinderGeometry(Math.max(s.hole_d_mm, 1.5), Math.max(s.hole_d_mm, 1.5) * 1.3, hh, 14), s.position_mm[0] - spec.center_mm[0], t + hh / 2, s.position_mm[1] - spec.center_mm[2])
  }
  return mergeGeometries(g, false) ?? new BoxGeometry(W, bh, D)
}

/** Lid slab with an inner lip, in mm, origin at the base's bottom centre (lid sits on top of the base). */
function lidGeometry(spec: EnclosureSpec): BufferGeometry {
  const [W, H, D] = spec.outer_mm
  const t = Math.max(spec.wall_mm, 0.8)
  const lh = Math.max(spec.lid_height_mm, 1.5)
  const slab = Math.max(Math.min(lh * 0.4, 3), 1.2)
  const y = H - lh
  const g: BufferGeometry[] = []
  put(g, new BoxGeometry(W, lh * 0.55 + 0.01, D), 0, y + lh - (lh * 0.55) / 2, 0)
  const lipH = Math.max(lh * 0.45, slab)
  const iw = W - 2 * t - 0.6
  const id = D - 2 * t - 0.6
  const lt = Math.max(t * 0.6, 0.8)
  put(g, new BoxGeometry(iw, lipH, lt), 0, y + lipH / 2, -id / 2 + lt / 2)
  put(g, new BoxGeometry(iw, lipH, lt), 0, y + lipH / 2, id / 2 - lt / 2)
  put(g, new BoxGeometry(lt, lipH, id - 2 * lt), -iw / 2 + lt / 2, y + lipH / 2, 0)
  put(g, new BoxGeometry(lt, lipH, id - 2 * lt), iw / 2 - lt / 2, y + lipH / 2, 0)
  return mergeGeometries(g, false) ?? new BoxGeometry(W, lh, D)
}

function CutoutMarks({ spec, lid }: { spec: EnclosureSpec; lid: boolean }) {
  const real = useForge((s) => s.renderMode === 'real')
  const [W, H, D] = spec.outer_mm
  const items = (spec.cutouts ?? []).filter((c) => (c.face === '+y') === lid)
  const mat = useMemo(
    () => (real ? new MeshBasicMaterial({ color: '#06080b', transparent: true, opacity: 0.8 }) : new MeshBasicMaterial({ color: new Color('#ffb347').multiplyScalar(1.5), transparent: true, opacity: 0.4, toneMapped: false, depthWrite: false })),
    [real],
  )
  useEffect(() => () => mat.dispose(), [mat])
  const place = (c: Cutout): { p: Vec3; r: Vec3 } => {
    const [u, v] = c.center_mm
    const e = 0.15
    switch (c.face) {
      case '+x': return { p: [W / 2 + e, H / 2 + v, u], r: [0, Math.PI / 2, 0] }
      case '-x': return { p: [-W / 2 - e, H / 2 + v, u], r: [0, -Math.PI / 2, 0] }
      case '+z': return { p: [u, H / 2 + v, D / 2 + e], r: [0, 0, 0] }
      case '-z': return { p: [u, H / 2 + v, -D / 2 - e], r: [0, Math.PI, 0] }
      case '+y': return { p: [u, H + e, v], r: [-Math.PI / 2, 0, 0] }
      default: return { p: [u, -e, v], r: [Math.PI / 2, 0, 0] }
    }
  }
  return (
    <group scale={MM}>
      {items.map((c, i) => {
        const { p, r } = place(c)
        return (
          <mesh key={i} position={p} rotation={r} material={mat}>
            {c.shape === 'circle' ? <circleGeometry args={[c.size_mm[0] / 2, 24]} /> : <planeGeometry args={[c.size_mm[0], c.size_mm[1]]} />}
          </mesh>
        )
      })}
    </group>
  )
}

/** Placeholder case drawn from the spec when no CAD GLB exists (or it failed to load). */
function PlaceholderPiece({ spec, lid }: { spec: EnclosureSpec; lid: boolean }) {
  const { real, xray, holo, edge } = useCaseMaterial()
  const geom = useMemo(() => (lid ? lidGeometry(spec) : trayGeometry(spec)), [spec, lid])
  const edges = useMemo(() => new EdgesGeometry(geom, 30), [geom])
  useEffect(() => () => geom.dispose(), [geom])
  useEffect(() => () => edges.dispose(), [edges])
  return (
    <>
      <group scale={MM}>
        <mesh geometry={geom} material={real ? frostedCase(xray) : holo} />
        <lineSegments geometry={edges} material={real ? realEdge : edge} />
      </group>
      <CutoutMarks spec={spec} lid={lid} />
    </>
  )
}

function AssemblyCase({ spec, cad }: { spec: EnclosureSpec; cad: Cad | null | undefined }) {
  const lidRef = useRef<Group>(null)
  useFrame(() => {
    lidRef.current?.position.set(anim.lid[0], anim.lid[1], anim.lid[2])
  })
  const base = cad?.glb_url
  const lidUrl = cad?.lid_glb_url
  const pos: Vec3 = [spec.center_mm[0] * MM, spec.center_mm[1] * MM, spec.center_mm[2] * MM]
  return (
    <group position={pos}>
      <Piece url={base} fallback={<PlaceholderPiece spec={spec} lid={false} />} />
      <group ref={lidRef}>
        {/* a base-only GLB is the whole closed case: no separate lid then */}
        {lidUrl ? <Piece url={lidUrl} fallback={<PlaceholderPiece spec={spec} lid />} /> : base ? null : <PlaceholderPiece spec={spec} lid />}
        <PartLabel text="ENCLOSURE" sub="3D PRINT" color={HINT_COLORS.cyan} hot={false} y={spec.outer_mm[1] * MM + 0.1} anchorY={spec.outer_mm[1] * MM} visibility={() => 1} />
      </group>
    </group>
  )
}

/**
 * The printed case. Scene v2 (enclosure spec + assembled parts): base and animated lid around the parts, from the
 * CAD GLBs or, without them, a placeholder drawn from the spec. v1: a hologram of the GLB parked beside the bench.
 */
export function Enclosure({ scene, cad, onBounds }: { scene: Scene; cad: Cad | null | undefined; onBounds: (s: Sphere | null) => void }) {
  if (isAssemblyScene(scene) && scene.enclosure) return <AssemblyCase spec={scene.enclosure} cad={cad} />
  if (!cad?.glb_url) return null
  return (
    <Boundary>
      <Suspense fallback={null}>
        <GhostModel url={cad.glb_url} parts={scene.parts} onBounds={onBounds} />
      </Suspense>
    </Boundary>
  )
}

