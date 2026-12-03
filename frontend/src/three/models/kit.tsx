// Tooling shared by the part models: a primitive collector that merges geometry per material role (one draw call per
// role), instanced rows for pins/holes (realistic mode only), and the component wrapper that applies materialFor().
import { useEffect, useLayoutEffect, useMemo } from 'react'
import type { FC } from 'react'
import {
  BoxGeometry,
  Color,
  CylinderGeometry,
  EdgesGeometry,
  Euler,
  InstancedMesh,
  LineBasicMaterial,
  Matrix4,
  Quaternion,
  SphereGeometry,
  Vector3,
} from 'three'
import type { BufferGeometry, Material } from 'three'
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js'
import type { ColorHint, MaterialRole, RenderMode, Vec3 } from '../../types'
import { HINT_HEX, materialFor } from '../materials'
import { MM } from '../explode'

export interface ModelProps {
  /** part size in mm: [x, y(up), z] */
  size: Vec3
  colorHint: ColorHint
  mode: RenderMode
  selected?: boolean
  dim?: boolean
  /** hover or selected: brightens hologram edges */
  hot?: boolean
}

interface Group {
  role: MaterialRole
  hint?: ColorHint
  geoms: BufferGeometry[]
}
interface InstGroup {
  role: MaterialRole
  hint?: ColorHint
  geom: BufferGeometry
  mats: Matrix4[]
}

interface Opts {
  hint?: ColorHint
  rx?: number
  ry?: number
  rz?: number
}

const _q = new Quaternion()
const _e = new Euler()
const _s = new Vector3(1, 1, 1)
function matrix(pos: Vec3, o: Opts = {}): Matrix4 {
  _e.set(o.rx ?? 0, o.ry ?? 0, o.rz ?? 0, 'XYZ')
  _q.setFromEuler(_e)
  return new Matrix4().compose(new Vector3(pos[0], pos[1], pos[2]), _q.clone(), _s)
}

/** Collects primitives (authored in mm, origin = part centre, Y up) grouped by material role. */
export class Builder {
  w: number
  h: number
  d: number
  /** true in realistic mode: tiny details and instanced rows are built; hologram drops them */
  detail: boolean
  groups = new Map<string, Group>()
  insts: InstGroup[] = []

  constructor(w: number, h: number, d: number, detail: boolean) {
    this.w = w
    this.h = h
    this.d = d
    this.detail = detail
  }

  /** y of the underside of the part */
  get y0() {
    return -this.h / 2
  }

  geo(role: MaterialRole, g: BufferGeometry, pos: Vec3, o: Opts = {}) {
    g.applyMatrix4(matrix(pos, o))
    const key = `${role}|${o.hint ?? ''}`
    let grp = this.groups.get(key)
    if (!grp) this.groups.set(key, (grp = { role, hint: o.hint, geoms: [] }))
    grp.geoms.push(g)
  }
  box(role: MaterialRole, size: Vec3, pos: Vec3, o: Opts = {}) {
    this.geo(role, new BoxGeometry(Math.max(size[0], 0.01), Math.max(size[1], 0.01), Math.max(size[2], 0.01)), pos, o)
  }
  /** cylinder along `axis` (default y); `rTop` for cones */
  cyl(role: MaterialRole, r: number, len: number, pos: Vec3, o: Opts & { axis?: 'x' | 'y' | 'z'; seg?: number; rTop?: number; open?: boolean } = {}) {
    const g = new CylinderGeometry(o.rTop ?? r, r, Math.max(len, 0.01), o.seg ?? 20, 1, !!o.open)
    if (o.axis === 'x') g.rotateZ(Math.PI / 2)
    else if (o.axis === 'z') g.rotateX(Math.PI / 2)
    this.geo(role, g, pos, o)
  }
  sph(role: MaterialRole, r: number, pos: Vec3, o: Opts & { seg?: number; sy?: number } = {}) {
    const g = new SphereGeometry(r, o.seg ?? 14, Math.max(8, Math.round((o.seg ?? 14) * 0.7)))
    if (o.sy) g.scale(1, o.sy, 1)
    this.geo(role, g, pos, o)
  }
  /** instanced boxes (realistic mode only) */
  instBox(role: MaterialRole, size: Vec3, positions: Vec3[], o: Opts = {}) {
    if (!this.detail || positions.length === 0) return
    this.insts.push({ role, hint: o.hint, geom: new BoxGeometry(size[0], size[1], size[2]), mats: positions.map((p) => matrix(p, o)) })
  }
  instCyl(role: MaterialRole, r: number, len: number, positions: Vec3[], o: Opts & { seg?: number } = {}) {
    if (!this.detail || positions.length === 0) return
    this.insts.push({ role, hint: o.hint, geom: new CylinderGeometry(r, r, len, o.seg ?? 8), mats: positions.map((p) => matrix(p, o)) })
  }
}

export interface Built {
  meshes: { role: MaterialRole; hint?: ColorHint; geom: BufferGeometry; edges: BufferGeometry | null }[]
  insts: { role: MaterialRole; hint?: ColorHint; mesh: InstancedMesh }[]
}

function build(w: number, h: number, d: number, detail: boolean, draw: (b: Builder) => void): Built {
  const b = new Builder(w, h, d, detail)
  draw(b)
  const meshes: Built['meshes'] = []
  for (const g of b.groups.values()) {
    const merged = g.geoms.length === 1 ? g.geoms[0] : mergeGeometries(g.geoms, false)
    if (!merged) continue
    if (g.geoms.length > 1) for (const x of g.geoms) x.dispose()
    meshes.push({ role: g.role, hint: g.hint, geom: merged, edges: detail ? null : new EdgesGeometry(merged, 28) })
  }
  const insts = b.insts.map((i) => {
    const mesh = new InstancedMesh(i.geom, undefined, i.mats.length)
    i.mats.forEach((m, k) => mesh.setMatrixAt(k, m))
    mesh.instanceMatrix.needsUpdate = true
    mesh.frustumCulled = false
    return { role: i.role, hint: i.hint, mesh }
  })
  return { meshes, insts }
}

const edgeMats = new Map<string, LineBasicMaterial>()
function edgeMaterial(hint: ColorHint, hot: boolean, dim: boolean): Material {
  const key = `${hint}|${hot ? 1 : 0}|${dim ? 1 : 0}`
  let m = edgeMats.get(key)
  if (!m) {
    m = new LineBasicMaterial({
      color: new Color(HINT_HEX[hint] ?? HINT_HEX.cyan).multiplyScalar(hot ? 3 : 1.7),
      transparent: true,
      opacity: dim ? 0.25 : 0.95,
      toneMapped: false,
    })
    edgeMats.set(key, m)
  }
  return m
}

const noRaycast = () => null

/**
 * Wrap a drawing function into a model component. `orient: 'x'` means the model is authored long along X (`'z'`: along Z) and is
 * turned 90 degrees when the part is declared long along the other axis, so the layout never stretches.
 */
export function defineModel(draw: (b: Builder) => void, opts: { orient?: 'x' | 'z' | 'free' } = {}): FC<ModelProps> {
  const Model: FC<ModelProps> = ({ size, colorHint, mode, selected = false, dim = false, hot = false }) => {
    const [sx, sy, sz] = size
    const turn = opts.orient === 'x' ? sz > sx : opts.orient === 'z' ? sx > sz : false
    const [w, h, d] = [Math.max(turn ? sz : sx, 0.5), Math.max(sy, 0.5), Math.max(turn ? sx : sz, 0.5)]
    const real = mode === 'real'
    const built = useMemo(() => build(w, h, d, real, draw), [w, h, d, real])
    useEffect(
      () => () => {
        for (const m of built.meshes) {
          m.geom.dispose()
          m.edges?.dispose()
        }
        for (const i of built.insts) {
          i.mesh.geometry.dispose()
          i.mesh.dispose()
        }
      },
      [built],
    )
    const opt = { selected, dim }
    const mat = (role: MaterialRole, hint?: ColorHint) => materialFor(role, mode, real ? (hint ?? colorHint) : colorHint, opt)
    useLayoutEffect(() => {
      for (const i of built.insts) i.mesh.material = materialFor(i.role, mode, real ? (i.hint ?? colorHint) : colorHint, opt)
    })
    return (
      <group scale={MM} rotation={[0, turn ? Math.PI / 2 : 0, 0]}>
        {built.meshes.map((m, i) => (
          <mesh key={i} geometry={m.geom} material={mat(m.role, m.hint)} castShadow={real} receiveShadow={real} />
        ))}
        {!real &&
          built.meshes.map((m, i) =>
            m.edges ? <lineSegments key={`e${i}`} geometry={m.edges} material={edgeMaterial(colorHint, hot, dim)} raycast={noRaycast} /> : null,
          )}
        {built.insts.map((i, k) => (
          <primitive key={`i${k}`} object={i.mesh} castShadow receiveShadow />
        ))}
      </group>
    )
  }
  return Model
}

// ---------------------------------------------------------------- shared pieces

export const clamp = (v: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, v))

/** Flat board of thickness t sitting on the bottom of the part. Returns the y of its top face. */
export function pcb(b: Builder, role: MaterialRole, t = 1.6, w = b.w, d = b.d, x = 0, z = 0): number {
  const th = Math.min(t, b.h * 0.45)
  b.box(role, [w, th, d], [x, b.y0 + th / 2, z])
  return b.y0 + th
}

/** Row of n positions along X starting at x0 with the given pitch. */
export function row(x0: number, n: number, pitch: number, y: number, z: number): Vec3[] {
  return Array.from({ length: n }, (_, i) => [x0 + i * pitch, y, z] as Vec3)
}

/** Male header: black strip plus metal pins (pins only in realistic mode). `ph` = pin height above the strip. */
export function maleHeader(b: Builder, cx: number, cz: number, n: number, yTop: number, hStrip: number, ph: number, pitch = 2.54, alongZ = false) {
  const len = n * pitch
  b.box('plastic_black', alongZ ? [2.54, hStrip, len] : [len, hStrip, 2.54], [cx, yTop + hStrip / 2, cz])
  const start = (alongZ ? cz : cx) - len / 2 + pitch / 2
  const pins = Array.from({ length: n }, (_, i) => (alongZ ? [cx, yTop + hStrip + ph / 2 - 0.2, start + i * pitch] : [start + i * pitch, yTop + hStrip + ph / 2 - 0.2, cz]) as Vec3)
  b.instBox('metal', [0.64, ph + 0.2, 0.64], pins)
  // the hologram keeps the idea of pins as one thin bar
  if (!b.detail) b.box('metal', alongZ ? [0.64, Math.max(ph, 0.3), len] : [len, Math.max(ph, 0.3), 0.64], [cx, yTop + hStrip + ph / 2, cz])
}

/** Female header: black socket strip with dark sockets (sockets only in realistic mode). */
export function femaleHeader(b: Builder, cx: number, z: number, n: number, yTop: number, hh: number, pitch = 2.54) {
  const len = n * pitch
  b.box('plastic_black', [len, hh, 2.54], [cx, yTop + hh / 2, z])
  const x0 = cx - len / 2 + pitch / 2
  b.instBox('chip', [1.1, 0.12, 1.1], row(x0, n, pitch, yTop + hh + 0.02, z))
}

/** Small SMD-style block. */
export function smd(b: Builder, role: MaterialRole, x: number, z: number, yTop: number, size: Vec3, o: Opts = {}) {
  if (!b.detail) return
  b.box(role, size, [x, yTop + size[1] / 2, z], o)
}

/** Micro-USB receptacle whose mouth faces -X (or +X with dir=1), overhanging the board edge slightly. */
export function usbMicro(b: Builder, xEdge: number, z: number, yTop: number, hh: number, dir: -1 | 1 = -1, wd = 7.6) {
  const len = 5.6
  const cx = xEdge - dir * (len / 2 - 1)
  b.box('metal', [len, hh, wd], [cx, yTop + hh / 2, z])
  if (b.detail) b.box('plastic_black', [0.6, hh * 0.45, wd * 0.72], [xEdge + dir * 1.4, yTop + hh / 2, z])
}

/** USB-C receptacle (rounded ends), mouth facing dir. */
export function usbC(b: Builder, xEdge: number, z: number, yTop: number, hh: number, dir: -1 | 1 = -1, wd = 9) {
  const len = 7
  const cx = xEdge - dir * (len / 2 - 1.2)
  const hgt = Math.min(hh, 3.3)
  b.box('metal', [len, hgt, wd - hgt], [cx, yTop + hgt / 2, z])
  b.cyl('metal', hgt / 2, len, [cx, yTop + hgt / 2, z - (wd - hgt) / 2], { axis: 'x', seg: 12 })
  b.cyl('metal', hgt / 2, len, [cx, yTop + hgt / 2, z + (wd - hgt) / 2], { axis: 'x', seg: 12 })
  if (b.detail) b.box('plastic_black', [0.5, hgt * 0.4, wd - hgt * 1.6], [xEdge + dir * 1.3, yTop + hgt / 2, z])
}

/** 6 mm tactile switch. */
export function tactile(b: Builder, x: number, z: number, yTop: number, s = 3.8, hh = 1.8) {
  b.box('plastic_black', [s, hh * 0.7, s], [x, yTop + hh * 0.35, z])
  b.cyl('plastic_white', s * 0.3, hh * 0.5, [x, yTop + hh * 0.7 + hh * 0.25, z], { seg: 12 })
  if (b.detail) b.box('metal', [s * 1.25, 0.15, s * 0.5], [x, yTop + 0.1, z])
}

/** Round electrolytic can, axis up. */
export function elecCap(b: Builder, x: number, z: number, yTop: number, r: number, hh: number, role: MaterialRole = 'plastic_black') {
  b.cyl(role, r, hh, [x, yTop + hh / 2, z], { seg: 18 })
  b.cyl('metal', r * 0.92, 0.2, [x, yTop + hh, z], { seg: 18 })
  // silver polarity stripe (open cylinder segment)
  b.geo('metal', new CylinderGeometry(r * 1.03, r * 1.03, hh * 0.8, 10, 1, true, 0.4, 0.9), [x, yTop + hh * 0.45, z])
}

/** DIP chip with legs: body length len (x) by wid (z). */
export function dip(b: Builder, x: number, z: number, yTop: number, len: number, wid: number, hh: number) {
  b.box('chip', [len, hh, wid], [x, yTop + hh / 2 + 0.4, z])
  if (b.detail) {
    const n = Math.max(2, Math.floor(len / 2.54))
    const x0 = x - ((n - 1) * 2.54) / 2
    b.instBox('metal', [0.5, 0.5, 0.9], [...row(x0, n, 2.54, yTop + 0.6, z - wid / 2 - 0.2), ...row(x0, n, 2.54, yTop + 0.6, z + wid / 2 + 0.2)])
    b.cyl('chip', 0.8, 0.1, [x - len / 2 + 1.6, yTop + hh + 0.45, z - wid / 2 + 1.4], { seg: 8 })
  }
}
