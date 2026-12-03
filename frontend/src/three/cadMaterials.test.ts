import { describe, expect, it } from 'vitest'
import { BoxGeometry, Color, Group, Mesh, MeshBasicMaterial, MeshPhysicalMaterial, MeshStandardMaterial } from 'three'
import { holoize, modelSourceFor, realifyMaterial } from './cadMaterials'
import type { SceneAssets, ScenePart } from '../types'

describe('realifyMaterial', () => {
  it('clamps and keeps colour', () => {
    const m = new MeshStandardMaterial({ color: '#cc3322', roughness: 0.05, metalness: 1 })
    const r = realifyMaterial(m) as MeshStandardMaterial
    expect(r).not.toBe(m)
    expect(r.roughness).toBeGreaterThanOrEqual(0.35)
    expect(r.metalness).toBeLessThanOrEqual(0.8)
    expect(r.color.getHexString()).toBe('cc3322')
    const rough = realifyMaterial(new MeshStandardMaterial({ roughness: 1 })) as MeshStandardMaterial
    expect(rough.roughness).toBe(0.9)
    expect(m.roughness).toBe(0.05)
  })
  it('converts basic materials to standard and keeps colour', () => {
    const r = realifyMaterial(new MeshBasicMaterial({ color: '#2244aa' })) as MeshStandardMaterial
    expect(r.isMeshStandardMaterial).toBe(true)
    expect(r.color.getHexString()).toBe('2244aa')
  })
  it('treats silver-grey as metal', () => {
    const r = realifyMaterial(new MeshStandardMaterial({ color: new Color('#c8c8cc'), metalness: 0, roughness: 1 })) as MeshStandardMaterial
    expect(r.metalness).toBe(0.7)
    expect(r.roughness).toBe(0.35)
  })
  it('handles physical materials', () => {
    const r = realifyMaterial(new MeshPhysicalMaterial({ color: '#112233', roughness: 0 }))
    expect((r as MeshPhysicalMaterial).roughness).toBe(0.35)
  })
})

describe('holoize', () => {
  it('replaces every mesh material and does not mutate the cached scene', () => {
    const orig = new MeshStandardMaterial({ color: 'red' })
    const g = new Group()
    g.add(new Mesh(new BoxGeometry(1, 1, 1), orig))
    const inner = new Group()
    inner.add(new Mesh(new BoxGeometry(1, 1, 1), orig))
    g.add(inner)
    const holo = new MeshBasicMaterial()
    const out = holoize(g, holo)
    expect(out).not.toBe(g)
    const mats: unknown[] = []
    out.traverse((o) => {
      if ((o as Mesh).isMesh) mats.push((o as Mesh).material)
    })
    expect(mats).toHaveLength(2)
    expect(mats.every((m) => m === holo)).toBe(true)
    g.traverse((o) => {
      if ((o as Mesh).isMesh) expect((o as Mesh).material).toBe(orig)
    })
  })
})

describe('modelSourceFor', () => {
  const base = { id: 'a', label: 'A', shape: 'box', size_mm: [1, 1, 1] } as unknown as ScenePart
  const assets = (glb: string | null): SceneAssets => ({
    parts: { a: { tier: glb ? 'kicad' : 'procedural', key: 'k', glb_url: glb, source_url: null, license: null, attribution: null, bbox_mm: null, note: '' } },
  })
  it('picks cad only when glb_url set', () => {
    expect(modelSourceFor({ ...base, model: 'led_5mm' } as ScenePart, assets('/partlib/glb/kicad/k.glb'))).toBe('cad')
    expect(modelSourceFor({ ...base, model: 'led_5mm' } as ScenePart, assets(null))).toBe('procedural')
    expect(modelSourceFor({ ...base, model: 'led_5mm' } as ScenePart, null)).toBe('procedural')
    expect(modelSourceFor(base, undefined)).toBe('primitive')
  })
})
