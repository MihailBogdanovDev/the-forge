import { describe, expect, it } from 'vitest'
import type { ScenePart } from '../types'
import { MM, assemblyCenter, benchLevel, boundingSphere, enclosurePlacement, explodedPosition, fitDistance, partsExtent, pinWorldPosition, sceneBounds } from './explode'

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

describe('framing helpers', () => {
  const parts = [part('a', [-50, 0, 0]), part('b', [50, 0, 20])]

  it('boundingSphere contains every input sphere', () => {
    const ss = [
      { center: [0, 0, 0] as [number, number, number], radius: 1 },
      { center: [4, 0, 0] as [number, number, number], radius: 1 },
    ]
    const b = boundingSphere(ss)!
    for (const s of ss) {
      expect(Math.hypot(s.center[0] - b.center[0], s.center[1] - b.center[1], s.center[2] - b.center[2]) + s.radius).toBeLessThanOrEqual(b.radius + 1e-9)
    }
    expect(boundingSphere([])).toBeNull()
  })

  it('sceneBounds grows when exploded and includes extras', () => {
    const c = assemblyCenter(parts)
    const a = sceneBounds(parts, c, 0)!
    const e = sceneBounds(parts, c, 1)!
    expect(e.radius).toBeGreaterThan(a.radius)
    const x = sceneBounds(parts, c, 0, [{ center: [5, 0, 0], radius: 1 }])!
    expect(x.radius).toBeGreaterThan(a.radius)
    expect(sceneBounds([], [0, 0, 0], 0)).toBeNull()
  })

  it('fitDistance scales with radius and narrow aspect', () => {
    expect(fitDistance(2, 40, 1.6)).toBeCloseTo(2 * fitDistance(1, 40, 1.6))
    expect(fitDistance(1, 40, 0.5)).toBeGreaterThan(fitDistance(1, 40, 1.6))
  })

  it('enclosurePlacement sits on +X side, on the grid', () => {
    const ext = partsExtent(parts)
    const size: [number, number, number] = [1.1, 0.45, 0.8]
    const p = enclosurePlacement(parts, size, 40)
    expect(p[0] - size[0] / 2).toBeCloseTo(ext.max[0] + 40 * MM)
    expect(p[1] - size[1] / 2).toBeCloseTo(benchLevel(parts))
    expect(p[2]).toBeCloseTo((ext.min[2] + ext.max[2]) / 2)
  })
})
