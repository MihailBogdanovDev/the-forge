import { Color, DoubleSide, MeshStandardMaterial, SRGBColorSpace } from 'three'
import type { Material, Mesh, Object3D } from 'three'
import type { SceneAssets, ScenePart } from '../types'

const hsl = { h: 0, s: 0, l: 0 }

/** KiCad pins and metal bodies come out as plain light-grey: low saturation, light. */
function looksLikeMetal(c: Color): boolean {
  c.getHSL(hsl, SRGBColorSpace)
  return hsl.s < 0.2 && hsl.l > 0.6 && hsl.l < 0.93 // white plastic stays plastic
}

const clamp = (v: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, v))

/** Cloned, believable PBR version of an imported material. Never mutates the input. */
export function realifyMaterial(m: Material): Material {
  const src = m as Material & { color?: Color; map?: unknown; isMeshStandardMaterial?: boolean }
  if (src.isMeshStandardMaterial) {
    const r = m.clone() as MeshStandardMaterial
    if (looksLikeMetal(r.color)) {
      r.metalness = 0.7
      r.roughness = 0.35
    } else {
      r.roughness = clamp(r.roughness, 0.35, 0.9)
      r.metalness = clamp(r.metalness, 0, 0.8)
    }
    return r
  }
  const r = new MeshStandardMaterial({
    color: src.color ? src.color.clone() : new Color('#888888'),
    map: (src.map as MeshStandardMaterial['map']) ?? null,
    roughness: 0.6,
    metalness: 0,
    transparent: m.transparent,
    opacity: m.opacity,
    side: m.side === DoubleSide ? DoubleSide : m.side,
  })
  if (looksLikeMetal(r.color)) {
    r.metalness = 0.7
    r.roughness = 0.35
  }
  return r
}

function forEachMesh(root: Object3D, fn: (m: Mesh) => void) {
  root.traverse((o) => {
    if ((o as Mesh).isMesh) fn(o as Mesh)
  })
}

/** Clone the scene and swap every mesh material for `mat`. The input (the cached GLTF scene) is untouched. */
export function holoize(scene: Object3D, mat: Material): Object3D {
  const clone = scene.clone(true)
  forEachMesh(clone, (m) => {
    m.material = mat
  })
  return clone
}

/** Clone with realistic materials (one realified copy per source material), shadows on. */
export function realify(scene: Object3D): Object3D {
  const clone = scene.clone(true)
  const cache = new Map<Material, Material>()
  forEachMesh(clone, (m) => {
    const conv = (x: Material) => {
      let r = cache.get(x)
      if (!r) cache.set(x, (r = realifyMaterial(x)))
      return r
    }
    m.material = Array.isArray(m.material) ? m.material.map(conv) : conv(m.material)
    m.castShadow = true
    m.receiveShadow = true
  })
  return clone
}

/** Which renderer a part gets: a resolved CAD GLB, the v2 procedural model, or the v1 primitive. */
export function modelSourceFor(part: ScenePart, assets?: SceneAssets | null): 'cad' | 'procedural' | 'primitive' {
  if (assets?.parts?.[part.id]?.glb_url) return 'cad'
  return part.model ? 'procedural' : 'primitive'
}
