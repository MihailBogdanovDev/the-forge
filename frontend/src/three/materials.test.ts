import { describe, expect, it } from 'vitest'
import { MeshPhysicalMaterial, MeshStandardMaterial, ShaderMaterial } from 'three'
import { materialFor, roleForShape } from './materials'
import { PART_MODELS } from '../types'

describe('materialFor', () => {
  it('real pcb is a MeshStandardMaterial #1f6b3a', () => {
    const m = materialFor('pcb', 'real', 'cyan') as MeshStandardMaterial
    expect(m).toBeInstanceOf(MeshStandardMaterial)
    expect(m.color.getHexString()).toBe('1f6b3a')
  })
  it('holo pcb is the hologram ShaderMaterial', () => {
    const m = materialFor('pcb', 'holo', 'cyan') as ShaderMaterial
    expect(m).toBeInstanceOf(ShaderMaterial)
    expect(m.uniforms.uAlpha).toBeDefined()
  })
  it('caches identical args', () => {
    expect(materialFor('metal', 'real', 'cyan')).toBe(materialFor('metal', 'real', 'cyan'))
    expect(materialFor('metal', 'holo', 'amber', { selected: true })).toBe(materialFor('metal', 'holo', 'amber', { selected: true }))
  })
  it('differs by mode, selected and dim', () => {
    expect(materialFor('chip', 'real', 'cyan')).not.toBe(materialFor('chip', 'holo', 'cyan'))
    expect(materialFor('chip', 'real', 'cyan')).not.toBe(materialFor('chip', 'real', 'cyan', { selected: true }))
    expect(materialFor('chip', 'real', 'cyan')).not.toBe(materialFor('chip', 'real', 'cyan', { dim: true }))
  })
  it('real plastic_color follows the hint; other roles ignore it', () => {
    expect(materialFor('plastic_color', 'real', 'red')).not.toBe(materialFor('plastic_color', 'real', 'green'))
    expect(materialFor('rubber', 'real', 'red')).toBe(materialFor('rubber', 'real', 'green'))
  })
  it('glass uses transmission', () => {
    const m = materialFor('glass', 'real', 'cyan') as MeshPhysicalMaterial
    expect(m).toBeInstanceOf(MeshPhysicalMaterial)
    expect(m.transmission).toBeGreaterThan(0.5)
  })
  it('dim makes real materials translucent', () => {
    const m = materialFor('pcb', 'real', 'cyan', { dim: true })
    expect(m.transparent).toBe(true)
    expect(m.opacity).toBeLessThan(0.5)
  })
})

describe('roleForShape', () => {
  it('maps v1 primitives', () => {
    expect(roleForShape('board')).toBe('pcb')
    expect(roleForShape('cylinder')).toBe('plastic_black')
    expect(roleForShape('box')).toBe('plastic_color')
  })
})

describe('PART_MODELS', () => {
  it('has unique keys including the fallbacks', () => {
    expect(new Set(PART_MODELS).size).toBe(PART_MODELS.length)
    expect(PART_MODELS).toContain('generic_box')
  })
})

import { enclosureMaterial } from './materials'
describe('enclosureMaterial', () => {
  it('is frosted physical, with a cached x-ray variant', () => {
    const f = enclosureMaterial(false) as MeshPhysicalMaterial
    expect(f).toBeInstanceOf(MeshPhysicalMaterial)
    expect(f.transmission).toBeCloseTo(0.6)
    expect(f.roughness).toBeCloseTo(0.5)
    expect(enclosureMaterial(false)).toBe(f)
    expect(enclosureMaterial(true).opacity).toBeCloseTo(0.15)
  })
})
