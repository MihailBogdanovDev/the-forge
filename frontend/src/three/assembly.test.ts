import { describe, expect, it } from 'vitest'
import type { GuideStep, Scene, ScenePart } from '../types'
import { MM } from './explode'
import { groupWindows, isAssemblyScene, lidPose, makeAssemblyCtx, partPose, pinAt, stepTargets } from './assembly'

const enclosure = {
  center_mm: [0, 0, 0] as [number, number, number],
  outer_mm: [140, 70, 95] as [number, number, number],
  wall_mm: 2,
  lid_height_mm: 8,
  standoffs: [],
  cutouts: [],
}

const part = (id: string, extra: Partial<ScenePart> = {}): ScenePart => ({
  id,
  label: id,
  shape: 'board',
  size_mm: [20, 6, 20],
  position_mm: [200, 3, 10],
  rotation_deg: [0, 0, 0],
  color_hint: 'cyan',
  pins: [],
  assembled_position_mm: [10, 12, -5],
  assembled_rotation_deg: [0, 90, 0],
  explode_order: 0,
  mount: 'enclosure',
  ...extra,
})

const scene = (parts: ScenePart[], enc: Scene['enclosure'] = enclosure): Scene => ({ parts, wires: [], enclosure: enc })
const near = (a: number[], b: number[], eps = 1e-9) => a.forEach((v, i) => expect(Math.abs(v - b[i])).toBeLessThan(eps))

describe('groupWindows', () => {
  it('gives the lid the first window [0, 1/G]', () => {
    const w = groupWindows([part('a', { explode_order: 0 }), part('b', { explode_order: 1 })])
    expect(w.get('__lid__')).toEqual([0, 1 / 3])
    expect(w.get('a')).toEqual([1 / 3, 2 / 3])
    expect(w.get('b')![0]).toBeCloseTo(2 / 3)
    expect(w.get('b')![1]).toBeCloseTo(1)
  })
  it('equal explode_order share a window; context props get none', () => {
    const w = groupWindows([part('a'), part('b'), part('pot', { is_context: true, explode_order: 5 })])
    expect(w.get('a')).toEqual(w.get('b'))
    expect(w.has('pot')).toBe(false)
    expect(w.get('__lid__')).toEqual([0, 1 / 2])
  })
  it('orders groups by explode_order ascending regardless of input order', () => {
    const w = groupWindows([part('late', { explode_order: 7 }), part('early', { explode_order: 2 })])
    expect(w.get('early')![0]).toBeLessThan(w.get('late')![0])
  })
})

describe('partPose', () => {
  const parts = [part('a', { explode_order: 0 }), part('b', { explode_order: 1 })]
  const ctx = makeAssemblyCtx(scene(parts))
  it('s=0 is the assembled pose, s=1 the bench pose', () => {
    const p = parts[0]
    const a = partPose(p, 0, ctx)
    near(a.position, [10 * MM, 12 * MM, -5 * MM])
    near(a.rotation, [0, Math.PI / 2, 0])
    const b = partPose(p, 1, ctx)
    near(b.position, [200 * MM, 3 * MM, 10 * MM])
    near(b.rotation, [0, 0, 0])
  })
  it('stays assembled until its window opens', () => {
    const p = parts[1]
    near(partPose(p, 0.3, ctx).position, [10 * MM, 12 * MM, -5 * MM])
  })
  it('at the window midpoint it is past the lift: y is at least liftY', () => {
    const p = parts[0]
    const [a, b] = ctx.windows.get('a')!
    const pose = partPose(p, (a + b) / 2, ctx)
    const liftY = (70 + 30 + 6) * MM
    expect(pose.position[1]).toBeGreaterThanOrEqual(liftY - 1e-6)
  })
  it('lifts straight up first (x,z unchanged early in the window)', () => {
    const p = parts[0]
    const [a, b] = ctx.windows.get('a')!
    const pose = partPose(p, a + (b - a) * 0.1, ctx)
    expect(pose.position[1]).toBeGreaterThan(12 * MM)
    near([pose.position[0], pose.position[2]], [10 * MM, -5 * MM])
  })
  it('external parts lift only 20 mm', () => {
    const ext = part('x', { mount: 'external', assembled_position_mm: [0, 10, 200], explode_order: 0 })
    const c = makeAssemblyCtx(scene([ext]))
    const [a, b] = c.windows.get('x')!
    const pose = partPose(ext, a + (b - a) * 0.5, c)
    expect(pose.position[1]).toBeGreaterThanOrEqual(30 * MM - 1e-6)
    expect(pose.position[1]).toBeLessThan(30 * MM + 5 * MM)
  })
  it('context props and parts without an assembled pose stay at their bench pose', () => {
    const pot = part('pot', { is_context: true, position_mm: [-100, 30, 0], assembled_position_mm: null })
    near(partPose(pot, 0.5, ctx).position, [-100 * MM, 30 * MM, 0])
    const legacy = part('old', { assembled_position_mm: null, assembled_rotation_deg: null })
    near(partPose(legacy, 0, ctx).position, [200 * MM, 3 * MM, 10 * MM])
  })
})

describe('lidPose', () => {
  const ctx = makeAssemblyCtx(scene([part('a')]))
  it('is zero when assembled, lifts 1.5 x outer height and slides +X when open', () => {
    near(lidPose(0, ctx), [0, 0, 0])
    const end = lidPose(1, ctx)
    expect(end[1]).toBeCloseTo(1.5 * 70 * MM, 6)
    expect(end[0]).toBeGreaterThan(0)
    // lid window is [0, 1/2]: fully open from there on
    near(lidPose(0.5, ctx), end)
  })
  it('is zero without an enclosure', () => {
    near(lidPose(1, makeAssemblyCtx(scene([part('a')], null))), [0, 0, 0])
  })
})

describe('stepTargets', () => {
  const parts = [part('a'), part('b'), part('c'), part('never')]
  const steps = [
    { n: 1, assembly_parts: ['a'] },
    { n: 2, assembly_parts: [] },
    { n: 3, assembly_parts: ['b', 'c'] },
    { n: 4, assembly_parts: [] },
  ] as unknown as GuideStep[]
  it('installed parts are 0, the rest 1, lid open until the last installing step', () => {
    expect(stepTargets(parts, steps, 1)).toMatchObject({ a: 0, b: 1, c: 1, never: 1, __lid__: 1 })
    expect(stepTargets(parts, steps, 2)).toMatchObject({ a: 0, b: 1, c: 1, never: 1, __lid__: 1 })
    expect(stepTargets(parts, steps, 3)).toMatchObject({ a: 0, b: 0, c: 0, never: 1, __lid__: 0 })
  })
  it('never-installed parts count as installed at the last step', () => {
    expect(stepTargets(parts, steps, 4)).toMatchObject({ a: 0, b: 0, c: 0, never: 0, __lid__: 0 })
  })
  it('context props are always 0', () => {
    const t = stepTargets([...parts, part('pot', { is_context: true })], steps, 1)
    expect(t.pot).toBe(0)
  })
})

describe('isAssemblyScene', () => {
  it('needs an enclosure and one assembled pose', () => {
    expect(isAssemblyScene(scene([part('a')]))).toBe(true)
    expect(isAssemblyScene(scene([part('a')], null))).toBe(false)
    expect(isAssemblyScene(scene([part('a', { assembled_position_mm: null })]))).toBe(false)
  })
  it('is false for a v1 scene', () => {
    const v1: Scene = { parts: [{ ...part('a'), assembled_position_mm: undefined, assembled_rotation_deg: undefined }], wires: [] }
    expect(isAssemblyScene(v1)).toBe(false)
  })
})

describe('pinAt', () => {
  it('rotates the pin offset by the pose rotation', () => {
    const p = part('a', { pins: [{ name: 'X', offset_mm: [10, 0, 0] }] })
    const w = pinAt(p, 'X', { position: [1, 1, 1], rotation: [0, Math.PI / 2, 0] })
    near(w, [1, 1, 1 - 10 * MM], 1e-6)
  })
})
