// Scene v2 assembly animation (spec 3.9). Pure: no React, no clocks. Scene units (1 mm = MM), rotations in radians.
import { Euler, Quaternion, Vector3 } from 'three'
import type { GuideStep, EnclosureSpec, Scene, ScenePart, Vec3 } from '../types'
import { MM, boundingSphere } from './explode'
import type { Sphere } from './explode'

export const LID_ID = '__lid__'

export interface Pose {
  position: Vec3
  rotation: Vec3
}

export interface AssemblyCtx {
  /** part id (and LID_ID) -> [start, end] of the slider range in which it moves */
  windows: Map<string, [number, number]>
  enclosure: EnclosureSpec | null
  /** top of the closed case (scene units) */
  topY: number
}

const clamp01 = (v: number) => (v < 0 ? 0 : v > 1 ? 1 : v)
const smooth = (t: number) => {
  const c = clamp01(t)
  return c * c * (3 - 2 * c)
}
const deg = (v: Vec3 | null | undefined): Vec3 => (v ? [(v[0] * Math.PI) / 180, (v[1] * Math.PI) / 180, (v[2] * Math.PI) / 180] : [0, 0, 0])
const mm = (v: Vec3): Vec3 => [v[0] * MM, v[1] * MM, v[2] * MM]

/** Parts that animate: scenery (is_context) stays put. */
const moves = (p: ScenePart) => !p.is_context

/** The lid is group -1 (window [0, 1/G]); parts are grouped by explode_order ascending and share equal windows. Context props get none. */
export function groupWindows(parts: ScenePart[]): Map<string, [number, number]> {
  const movers = parts.filter(moves)
  const orders = [...new Set(movers.map((p) => p.explode_order ?? 0))].sort((a, b) => a - b)
  const g = orders.length + 1
  const out = new Map<string, [number, number]>()
  out.set(LID_ID, [0, 1 / g])
  for (const p of movers) {
    const k = orders.indexOf(p.explode_order ?? 0) + 1
    out.set(p.id, [k / g, (k + 1) / g])
  }
  return out
}

export function makeAssemblyCtx(scene: Scene): AssemblyCtx {
  const enc = scene.enclosure ?? null
  return {
    windows: groupWindows(scene.parts ?? []),
    enclosure: enc,
    topY: enc ? (enc.center_mm[1] + enc.outer_mm[1]) * MM : 0,
  }
}

/** Has an enclosure and at least one assembled pose; otherwise the v1 radial explode applies. */
export function isAssemblyScene(scene: Scene | null | undefined): boolean {
  if (!scene?.enclosure) return false
  return (scene.parts ?? []).some((p) => !!p.assembled_position_mm)
}

/** Raw (linear) local progress 0..1 of a window for slider value s. */
export function localT(s: number, w: [number, number] | undefined): number {
  const [a, b] = w ?? [0, 1]
  return b > a ? clamp01((s - a) / (b - a)) : s >= b ? 1 : 0
}

/** Lid offset (scene units) for a raw local t: lifts 1.5 x outer height, then slides +X slightly. */
export function lidPoseAtT(t: number, ctx: AssemblyCtx): Vec3 {
  const enc = ctx.enclosure
  if (!enc || t <= 0) return [0, 0, 0]
  const e = smooth(t)
  const lift = clamp01(e / 0.75)
  const slide = clamp01((e - 0.55) / 0.45)
  return [enc.outer_mm[0] * 0.18 * MM * slide, enc.outer_mm[1] * 1.5 * MM * lift, 0]
}

export function lidPose(s: number, ctx: AssemblyCtx): Vec3 {
  return lidPoseAtT(localT(s, ctx.windows.get(LID_ID)), ctx)
}

const BENCH_ONLY = (p: ScenePart) => p.is_context || !p.assembled_position_mm

/** Bench (exploded) pose of a part. */
export function benchPose(p: ScenePart): Pose {
  return { position: mm(p.position_mm), rotation: deg(p.rotation_deg) }
}

const qa = new Quaternion()
const qb = new Quaternion()
const ea = new Euler()

/**
 * Pose for a raw local progress t (0 = assembled, 1 = bench).
 * Lift straight up over eased 0-0.4, then travel with a gentle arc over 0.4-1 (rotation slerps over the same span).
 * `lidOffset` carries lid-mounted parts along with the lid.
 */
export function partPoseAtT(part: ScenePart, t: number, ctx: AssemblyCtx, lidOffset: Vec3 = [0, 0, 0]): Pose {
  const bench = benchPose(part)
  if (BENCH_ONLY(part)) return bench
  const A0 = mm(part.assembled_position_mm as Vec3)
  const rotA = deg(part.assembled_rotation_deg ?? part.rotation_deg)
  const lidMounted = part.mount === 'lid'
  const A: Vec3 = lidMounted ? [A0[0] + lidOffset[0], A0[1] + lidOffset[1], A0[2] + lidOffset[2]] : A0
  const B = bench.position
  const e = smooth(t)
  if (e <= 0) return { position: A, rotation: rotA }
  if (e >= 1) return { position: B, rotation: bench.rotation }

  let liftY = part.mount === 'external' ? A[1] + 20 * MM : ctx.topY + 30 * MM + part.size_mm[1] * MM
  if (lidMounted) liftY = Math.max(liftY, A[1] + 20 * MM)
  const p1 = clamp01(e / 0.4)
  const u = clamp01((e - 0.4) / 0.6)
  const yLift = A[1] + (liftY - A[1]) * p1
  const y = u <= 0 ? yLift : liftY + (B[1] - liftY) * smooth((u - 0.5) / 0.5) + Math.sin(Math.PI * u) * 4 * MM
  const position: Vec3 = [A[0] + (B[0] - A[0]) * u, y, A[2] + (B[2] - A[2]) * u]

  let rotation = bench.rotation
  if (u <= 0) rotation = rotA
  else {
    qa.setFromEuler(ea.set(rotA[0], rotA[1], rotA[2], 'XYZ'))
    qb.setFromEuler(ea.set(bench.rotation[0], bench.rotation[1], bench.rotation[2], 'XYZ'))
    qa.slerp(qb, u)
    ea.setFromQuaternion(qa, 'XYZ')
    rotation = [ea.x, ea.y, ea.z]
  }
  return { position, rotation }
}

/** Pose at slider value s (0 assembled .. 1 bench), using the part's own window. */
export function partPose(part: ScenePart, s: number, ctx: AssemblyCtx): Pose {
  return partPoseAtT(part, localT(s, ctx.windows.get(part.id)), ctx, lidPose(s, ctx))
}

/** World position of a named pin for an animated pose (falls back to the part centre). */
export function pinAt(part: ScenePart, pinName: string, pose: Pose): Vec3 {
  const pin = part.pins?.find((p) => p.name === pinName)
  if (!pin) return [...pose.position] as Vec3
  const o = new Vector3(...mm(pin.offset_mm)).applyEuler(new Euler(pose.rotation[0], pose.rotation[1], pose.rotation[2], 'XYZ'))
  return [pose.position[0] + o.x, pose.position[1] + o.y, pose.position[2] + o.z]
}

/**
 * Step view: for step n every part installed by a step <= n is assembled (0), the rest sit on the bench (1).
 * The lid closes only at the last step that installs anything; parts no step installs count as installed at the last step.
 */
export function stepTargets(parts: ScenePart[], steps: GuideStep[], n: number): Record<string, 0 | 1> {
  const installedAt = new Map<string, number>()
  let lastInstall = -Infinity
  let last = -Infinity
  for (const s of steps) {
    last = Math.max(last, s.n)
    const ap = s.assembly_parts ?? []
    if (ap.length > 0) lastInstall = Math.max(lastInstall, s.n)
    for (const id of ap) if (!installedAt.has(id) || s.n < (installedAt.get(id) as number)) installedAt.set(id, s.n)
  }
  const out: Record<string, 0 | 1> = {}
  for (const p of parts) {
    if (p.is_context) out[p.id] = 0
    else if (installedAt.has(p.id)) out[p.id] = (installedAt.get(p.id) as number) <= n ? 0 : 1
    else out[p.id] = n >= last ? 0 : 1
  }
  out[LID_ID] = lastInstall === -Infinity || n >= lastInstall ? 0 : 1
  return out
}

/** Sphere covering both the assembled and the exploded layouts (case, open lid included), so the camera needs no re-framing. */
/** Framing for the assembled state only: the closed case plus parts/props in their assembled poses. */
export function assembledBounds(scene: Scene): Sphere | null {
  const spheres: Sphere[] = []
  for (const p of scene.parts ?? []) {
    const r = (Math.hypot(p.size_mm[0], p.size_mm[1], p.size_mm[2]) / 2) * MM
    spheres.push({ center: mm(p.assembled_position_mm ?? p.position_mm), radius: r })
  }
  const enc = scene.enclosure
  if (enc) {
    const [w, h, d] = enc.outer_mm
    spheres.push({
      center: [enc.center_mm[0] * MM, (enc.center_mm[1] + h / 2) * MM, enc.center_mm[2] * MM],
      radius: (Math.hypot(w, h, d) / 2) * MM,
    })
  }
  return boundingSphere(spheres)
}

export function assemblyBounds(scene: Scene): Sphere | null {
  const ctx = makeAssemblyCtx(scene)
  const spheres: Sphere[] = []
  for (const p of scene.parts ?? []) {
    const r = (Math.hypot(p.size_mm[0], p.size_mm[1], p.size_mm[2]) / 2) * MM
    spheres.push({ center: mm(p.position_mm), radius: r })
    if (p.assembled_position_mm) spheres.push({ center: mm(p.assembled_position_mm), radius: r })
  }
  const enc = ctx.enclosure
  if (enc) {
    const [w, h, d] = enc.outer_mm
    const c: Vec3 = [enc.center_mm[0] * MM, (enc.center_mm[1] + h / 2) * MM, enc.center_mm[2] * MM]
    const r = (Math.hypot(w, h, d) / 2) * MM
    spheres.push({ center: c, radius: r })
    const lid = lidPoseAtT(1, ctx)
    spheres.push({ center: [c[0] + lid[0], c[1] + lid[1], c[2] + lid[2]], radius: r * 0.6 })
  }
  return boundingSphere(spheres)
}
