import { describe, expect, it } from 'vitest'
import type { LogEntry } from '../types'
import { formatLogData, formatLogLine, formatLogTime, mergeLog, unreadErrors } from './logFormat'

const e = (seq: number, extra: Partial<LogEntry> = {}): LogEntry => ({
  seq,
  ts: '2026-12-03T10:00:00Z',
  stage: 'design',
  level: 'info',
  msg: `m${seq}`,
  data: {},
  ...extra,
})

describe('mergeLog', () => {
  it('dedups by seq and sorts ascending', () => {
    const out = mergeLog([e(3), e(1)], [e(2), e(3, { msg: 'dup' }), e(1)])
    expect(out.map((x) => x.seq)).toEqual([1, 2, 3])
  })
  it('keeps the existing entry on duplicates', () => {
    const out = mergeLog([e(1, { msg: 'first' })], [e(1, { msg: 'second' })])
    expect(out[0].msg).toBe('first')
  })
  it('does not mutate inputs and handles empty', () => {
    const a = [e(2)]
    expect(mergeLog(a, [])).toEqual(a)
    expect(mergeLog([], [])).toEqual([])
    expect(a).toHaveLength(1)
  })
})

describe('formatLogTime', () => {
  it('is HH:MM:SS', () => {
    expect(formatLogTime('2026-12-03T10:00:00Z')).toMatch(/^\d{2}:\d{2}:\d{2}$/)
  })
  it('falls back for invalid input', () => {
    expect(formatLogTime('nope')).toBe('--:--:--')
  })
})

describe('formatLogData / formatLogLine', () => {
  it('renders key=value pairs', () => {
    expect(formatLogData({ a: 1, b: 'x' })).toBe('a=1 b=x')
    expect(formatLogData({})).toBe('')
  })
  it('builds a copyable line', () => {
    const line = formatLogLine(e(1, { level: 'warn', data: { n: 2 } }))
    expect(line).toMatch(/^\d{2}:\d{2}:\d{2} WARN design\s+m1 n=2$/)
  })
})

describe('unreadErrors', () => {
  it('counts errors past the last-seen seq', () => {
    const log = [e(1, { level: 'error' }), e(2), e(3, { level: 'error' })]
    expect(unreadErrors(log, 1)).toBe(1)
    expect(unreadErrors(log, 0)).toBe(2)
  })
})
