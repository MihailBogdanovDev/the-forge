import { afterEach, describe, expect, it, vi } from 'vitest'
import { parseLogEvent, rerunModels } from './api'

const entry = { seq: 4, ts: '2026-12-03T10:00:00Z', stage: 'design', level: 'warn', msg: 'hi', data: { a: 1 } }

describe('parseLogEvent', () => {
  it('accepts a flat entry', () => {
    expect(parseLogEvent(entry)?.seq).toBe(4)
  })
  it('accepts a flat entry with a type field', () => {
    expect(parseLogEvent({ type: 'log', ...entry })?.msg).toBe('hi')
  })
  it('accepts a wrapped entry', () => {
    expect(parseLogEvent({ type: 'log', entry })?.level).toBe('warn')
    expect(parseLogEvent({ type: 'log', data: entry })?.stage).toBe('design')
  })
  it('fills defaults and rejects junk', () => {
    expect(parseLogEvent({ seq: 1, msg: 'x' })).toMatchObject({ stage: null, level: 'info', data: {} })
    expect(parseLogEvent({ foo: 1 })).toBeNull()
    expect(parseLogEvent(null)).toBeNull()
  })
})

describe('api.rerunModels', () => {
  afterEach(() => vi.unstubAllGlobals())
  it('posts to /models', async () => {
    const f = vi.fn().mockResolvedValue({ ok: true, status: 202, statusText: 'Accepted', json: async () => ({}) })
    vi.stubGlobal('fetch', f)
    await rerunModels('abc')
    expect(f).toHaveBeenCalledWith('/api/projects/abc/models', { method: 'POST' })
  })
  it('throws on 409', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: false, status: 409, statusText: 'Conflict', json: async () => ({ detail: 'running' }) }))
    await expect(rerunModels('abc')).rejects.toThrow(/409/)
  })
})
