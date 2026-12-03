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
