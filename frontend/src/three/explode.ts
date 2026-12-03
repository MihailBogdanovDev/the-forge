import { Euler, Vector3 } from 'three'
import type { ScenePart, Vec3 } from '../types'

/** 1 mm in scene units. */
export const MM = 0.01

const EXPLODE_DISTANCE = 1.2

/** Centre of the assembly in scene units (mean of part centres). Empty -> origin. */
export function assemblyCenter(parts: ScenePart[]): Vec3 {
  if (!parts || parts.length === 0) return [0, 0, 0]
  let x = 0, y = 0, z = 0
  for (const p of parts) {
    x += p.position_mm[0]
    y += p.position_mm[1]
    z += p.position_mm[2]
  }
  const n = parts.length
  return [(x / n) * MM, (y / n) * MM, (z / n) * MM]
}

/** Position of a part's centre for an explode factor 0..1 (scene units). */
export function explodedPosition(part: ScenePart, center: Vec3, factor: number): Vec3 {
  const p: Vec3 = [part.position_mm[0] * MM, part.position_mm[1] * MM, part.position_mm[2] * MM]
  if (!factor) return p
  // +y bias lifts parts upward as they separate
  const dir = new Vector3(p[0] - center[0], p[1] - center[1] + 0.5, p[2] - center[2])
  if (dir.lengthSq() < 1e-12) dir.set(0, 1, 0)
  dir.normalize().multiplyScalar(factor * EXPLODE_DISTANCE)
  return [p[0] + dir.x, p[1] + dir.y, p[2] + dir.z]
}

/** World position of a named pin on a (possibly exploded, rotated) part. Falls back to the part centre. */
export function pinWorldPosition(part: ScenePart, pinName: string, center: Vec3, factor: number): Vec3 {
  const base = explodedPosition(part, center, factor)
  const pin = part.pins?.find((p) => p.name === pinName)
  if (!pin) return base
  const [rx, ry, rz] = part.rotation_deg ?? [0, 0, 0]
  const off = new Vector3(pin.offset_mm[0] * MM, pin.offset_mm[1] * MM, pin.offset_mm[2] * MM).applyEuler(
    new Euler((rx * Math.PI) / 180, (ry * Math.PI) / 180, (rz * Math.PI) / 180, 'XYZ'),
  )
  return [base[0] + off.x, base[1] + off.y, base[2] + off.z]
}

/** Y (scene units) at which to draw the bench grid: just below the lowest part, never above 0. */
export function benchLevel(parts: ScenePart[]): number {
  let low = 0
  for (const p of parts ?? []) {
    const bottom = (p.position_mm[1] - p.size_mm[1] / 2) * MM
    if (bottom < low) low = bottom
  }
  return low - 0.005
}

export interface Sphere {
  center: Vec3
  radius: number
}

/** Smallest-ish sphere enclosing all given spheres (AABB centre, then grown to contain each). Empty -> null. */
export function boundingSphere(spheres: Sphere[]): Sphere | null {
  if (!spheres || spheres.length === 0) return null
  const lo: Vec3 = [Infinity, Infinity, Infinity]
  const hi: Vec3 = [-Infinity, -Infinity, -Infinity]
  for (const s of spheres) {
    for (let i = 0; i < 3; i++) {
      lo[i] = Math.min(lo[i], s.center[i] - s.radius)
      hi[i] = Math.max(hi[i], s.center[i] + s.radius)
    }
  }
  const c: Vec3 = [(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, (lo[2] + hi[2]) / 2]
  let r = 0
  for (const s of spheres) r = Math.max(r, Math.hypot(s.center[0] - c[0], s.center[1] - c[1], s.center[2] - c[2]) + s.radius)
  return { center: c, radius: r }
}

/** Bounding sphere of all parts at the given explode factor, plus optional extra spheres (e.g. the enclosure). */
export function sceneBounds(parts: ScenePart[], center: Vec3, factor: number, extra: Sphere[] = []): Sphere | null {
  const spheres: Sphere[] = (parts ?? []).map((p) => ({
    center: explodedPosition(p, center, factor),
    radius: (Math.hypot(p.size_mm[0], p.size_mm[1], p.size_mm[2]) / 2) * MM,
  }))
  return boundingSphere([...spheres, ...extra])
}

/** Camera distance at which a sphere of `radius` fits the viewport (vertical fov in degrees). */
export function fitDistance(radius: number, fovDeg: number, aspect: number, margin = 1.15): number {
  const v = (fovDeg * Math.PI) / 360
  const h = Math.atan(Math.tan(v) * Math.max(aspect, 0.1))
  return (radius * margin) / Math.sin(Math.min(v, h))
}

/** Scene-unit extents (min/max) of the parts in their assembled positions. */
export function partsExtent(parts: ScenePart[]): { min: Vec3; max: Vec3 } {
  const min: Vec3 = [Infinity, Infinity, Infinity]
  const max: Vec3 = [-Infinity, -Infinity, -Infinity]
  for (const p of parts ?? []) {
    for (let i = 0; i < 3; i++) {
      min[i] = Math.min(min[i], (p.position_mm[i] - p.size_mm[i] / 2) * MM)
      max[i] = Math.max(max[i], (p.position_mm[i] + p.size_mm[i] / 2) * MM)
    }
  }
  if (!isFinite(min[0])) return { min: [0, 0, 0], max: [0, 0, 0] }
  return { min, max }
}

/**
 * Centre of the enclosure ghost (scene units): beside the bench on +X with a gap,
 * resting on the grid, centred on the parts in Z. `size` is the enclosure size in scene units.
 */
export function enclosurePlacement(parts: ScenePart[], size: Vec3, gapMm = 40): Vec3 {
  const { min, max } = partsExtent(parts)
  return [max[0] + gapMm * MM + size[0] / 2, benchLevel(parts) + size[1] / 2, (min[2] + max[2]) / 2]
}
