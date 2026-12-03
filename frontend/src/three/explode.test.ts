import { describe, expect, it } from 'vitest'
import type { ScenePart } from '../types'
import { MM, assemblyCenter, benchLevel, explodedPosition, pinWorldPosition } from './explode'

const part = (id: string, pos: [number, number, number], extra: Partial<ScenePart> = {}): ScenePart => ({
  id,
  label: id,
  shape: 'box',
  size_mm: [10, 10, 10],
  position_mm: pos,
  rotation_deg: [0, 0, 0],
  color_hint: 'cyan',
  pins: [{ name: 'A', offset_mm: [5, 0, 0] }],
  ...extra,
})

const dist = (a: number[], b: number[]) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2])

describe('explode', () => {
  const parts = [part('a', [-50, 0, 0]), part('b', [50, 0, 0])]
  const c = assemblyCenter(parts)

  it('factor 0 returns original position', () => {
    const p = explodedPosition(parts[0], c, 0)
    expect(p[0]).toBeCloseTo(-50 * MM)
    expect(p[1]).toBeCloseTo(0)
    expect(p[2]).toBeCloseTo(0)
  })

  it('factor 1 moves part away from center', () => {
    const before = dist(parts[0].position_mm.map((v) => v * MM), c)
    const after = dist(explodedPosition(parts[0], c, 1), c)
    expect(after).toBeGreaterThan(before)
  })

  it('part at the centre rises straight up', () => {
    const solo = [part('s', [0, 0, 0])]
    const p = explodedPosition(solo[0], assemblyCenter(solo), 1)
    expect(p[0]).toBeCloseTo(0)
    expect(p[2]).toBeCloseTo(0)
    expect(p[1]).toBeGreaterThan(0)
  })

  it('missing pin falls back to part center', () => {
    const pos = explodedPosition(parts[1], c, 0.5)
    expect(pinWorldPosition(parts[1], 'NOPE', c, 0.5)).toEqual(pos)
  })

  it('pin offset is rotated with the part', () => {
    const r = part('r', [0, 0, 0], { rotation_deg: [0, 90, 0] })
    const w = pinWorldPosition(r, 'A', [0, 0, 0], 0)
    expect(w[0]).toBeCloseTo(0)
    expect(Math.abs(w[2])).toBeCloseTo(5 * MM)
  })

  it('empty parts list center is origin', () => {
    expect(assemblyCenter([])).toEqual([0, 0, 0])
    expect(benchLevel([])).toBeLessThan(0)
  })
})
