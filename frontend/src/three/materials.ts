import {
  Color,
  DoubleSide,
  MeshPhysicalMaterial,
  MeshStandardMaterial,
} from 'three'
import type { Material, ShaderMaterial } from 'three'
import type { ColorHint, MaterialRole, RenderMode } from '../types'
import { makeHoloMaterial } from './holoShader'

export const HINT_HEX: Record<ColorHint, string> = {
  cyan: '#3fd8ff',
  amber: '#ffb347',
  green: '#5dffa8',
  red: '#ff5d6c',
  violet: '#b18cff',
}

/** Realistic plastics: colour hints mapped to believable (less neon) hues. */
const REAL_HINT: Record<ColorHint, string> = {
  cyan: '#2f9fc4',
  amber: '#e0902a',
  green: '#2e9e5b',
  red: '#c0392b',
  violet: '#7a55c4',
}

export interface MaterialOpts {
  selected?: boolean
  dim?: boolean
}

interface RealSpec {
  color: string
  roughness: number
  metalness?: number
  physical?: Partial<{
    transmission: number
    ior: number
    thickness: number
    clearcoat: number
    clearcoatRoughness: number
  }>
  opacity?: number
  emissive?: string
  emissiveIntensity?: number
}

export const REAL_SPECS: Record<MaterialRole, RealSpec> = {
  pcb: { color: '#1f6b3a', roughness: 0.55, metalness: 0.1 },
  pcb_blue: { color: '#1d4e9e', roughness: 0.55, metalness: 0.1 },
  pcb_black: { color: '#14161a', roughness: 0.5, metalness: 0.15 },
  metal: { color: '#c8ccd0', roughness: 0.3, metalness: 1 },
  copper: { color: '#b87333', roughness: 0.35, metalness: 1 },
  chip: { color: '#151515', roughness: 0.6, metalness: 0.05 },
  plastic_black: { color: '#1a1a1c', roughness: 0.5, metalness: 0 },
  plastic_white: { color: '#e8e8e4', roughness: 0.45, metalness: 0 },
  plastic_color: { color: '#ffffff', roughness: 0.45, metalness: 0 }, // overridden by colour hint
  rubber: { color: '#222222', roughness: 0.9, metalness: 0 },
  foam: { color: '#3a3d42', roughness: 1, metalness: 0 },
  glass: { color: '#ffffff', roughness: 0.05, metalness: 0, opacity: 0.35, physical: { transmission: 0.9, ior: 1.5, thickness: 0.4 } },
  screen: { color: '#050b10', roughness: 0.2, metalness: 0, emissive: '#1a5a78', emissiveIntensity: 0.6, physical: { clearcoat: 1, clearcoatRoughness: 0.1 } },
  water: { color: '#6fb8e8', roughness: 0.05, metalness: 0, opacity: 0.55, physical: { transmission: 0.8, ior: 1.33, thickness: 0.5 } },
  soil: { color: '#3b2a1c', roughness: 1, metalness: 0 },
  ceramic: { color: '#e9e4d8', roughness: 0.3, metalness: 0 },
}

/** Hologram look per role: [alpha, colour brightness]. Metal and chips read brighter, pcb fainter. */
export const HOLO_SPECS: Record<MaterialRole, { alpha: number; gain: number }> = {
  pcb: { alpha: 0.2, gain: 0.8 },
  pcb_blue: { alpha: 0.2, gain: 0.8 },
  pcb_black: { alpha: 0.18, gain: 0.7 },
  metal: { alpha: 0.3, gain: 1.35 },
  copper: { alpha: 0.28, gain: 1.25 },
  chip: { alpha: 0.32, gain: 1.3 },
  plastic_black: { alpha: 0.2, gain: 1 },
  plastic_white: { alpha: 0.22, gain: 1 },
  plastic_color: { alpha: 0.2, gain: 1 },
  rubber: { alpha: 0.16, gain: 0.8 },
  foam: { alpha: 0.16, gain: 0.8 },
  glass: { alpha: 0.12, gain: 0.9 },
  screen: { alpha: 0.28, gain: 1.2 },
  water: { alpha: 0.14, gain: 0.9 },
  soil: { alpha: 0.16, gain: 0.7 },
  ceramic: { alpha: 0.22, gain: 1 },
}

const cache = new Map<string, Material>()
const holoMats = new Set<ShaderMaterial>()

/** Advance the clock uniform of every cached hologram material (call once per frame from the canvas). */
export function tickHoloMaterials(t: number) {
  for (const m of holoMats) m.uniforms.uTime.value = t
}

function build(role: MaterialRole, mode: RenderMode, hint: ColorHint, selected: boolean, dim: boolean): Material {
  if (mode === 'holo') {
    const spec = HOLO_SPECS[role]
    const m = makeHoloMaterial(HINT_HEX[hint] ?? HINT_HEX.cyan, spec.alpha, selected ? 1 : 0, dim ? 1 : 0)
    ;(m.uniforms.uColor.value as Color).multiplyScalar(spec.gain)
    holoMats.add(m)
    return m
  }
  const spec = REAL_SPECS[role]
  const color = role === 'plastic_color' ? (REAL_HINT[hint] ?? REAL_HINT.cyan) : spec.color
  const common = {
    color,
    roughness: spec.roughness,
    metalness: spec.metalness ?? 0,
    emissive: new Color(spec.emissive ?? '#000000'),
    emissiveIntensity: spec.emissiveIntensity ?? 1,
  }
  let m: MeshStandardMaterial
  if (spec.physical) {
    m = new MeshPhysicalMaterial({ ...common, ...spec.physical })
  } else {
    m = new MeshStandardMaterial(common)
  }
  if (spec.opacity !== undefined) {
    m.transparent = true
    m.opacity = spec.opacity
    m.depthWrite = false
    m.side = DoubleSide
  }
  if (selected) {
    m.emissive = new Color('#3fd8ff')
    m.emissiveIntensity = 0.35
  }
  if (dim) {
    m.transparent = true
    m.opacity = (spec.opacity ?? 1) * 0.3
    m.depthWrite = false
  }
  return m
}

/**
 * Role -> material, cached per (role, mode, hint, selected, dim).
 * In real mode the colour hint only matters for `plastic_color`, so other roles share one instance.
 * Hologram materials are shared ShaderMaterials; their clock is advanced by `tickHoloMaterials`.
 */
export function materialFor(role: MaterialRole, mode: RenderMode, colorHint: ColorHint, opts: MaterialOpts = {}): Material {
  const selected = !!opts.selected
  const dim = !!opts.dim
  const hintKey = mode === 'real' && role !== 'plastic_color' ? '-' : colorHint
  const key = `${role}|${mode}|${hintKey}|${selected ? 1 : 0}|${dim ? 1 : 0}`
  let m = cache.get(key)
  if (!m) {
    m = build(role, mode, colorHint, selected, dim)
    cache.set(key, m)
  }
  return m
}

/** Default role for the v1 primitive shapes. */
export function roleForShape(shape: 'box' | 'cylinder' | 'board'): MaterialRole {
  return shape === 'board' ? 'pcb' : shape === 'cylinder' ? 'plastic_black' : 'plastic_color'
}

/** Insulated-wire colours by signal for realistic mode. */
export const REAL_WIRE_COLORS: Record<string, string> = {
  power: '#d32f2f',
  ground: '#151515',
  data: '#e6c619',
  i2c: '#2a6fd6',
  spi: '#8e44ad',
  uart: '#e67e22',
  analog: '#2e9e5b',
  pwm: '#ee7bb0',
  other: '#c9c9c9',
}

/** Frosted translucent PLA for the printed case (real mode). `xray` drops it to a faint ghost. */
export function enclosureMaterial(xray: boolean): Material {
  const key = `enclosure|${xray ? 'xray' : 'frost'}`
  let m = cache.get(key)
  if (!m) {
    m = xray
      ? new MeshPhysicalMaterial({ color: '#dfe6ea', roughness: 0.4, metalness: 0, transparent: true, opacity: 0.15, depthWrite: false, side: DoubleSide })
      : new MeshPhysicalMaterial({
          color: '#e6e2d8',
          roughness: 0.5,
          metalness: 0,
          transmission: 0.6,
          thickness: 0.03,
          ior: 1.4,
          transparent: true,
          opacity: 0.92,
          side: DoubleSide,
        })
    cache.set(key, m)
  }
  return m
}
