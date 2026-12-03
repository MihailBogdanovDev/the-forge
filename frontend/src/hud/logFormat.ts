import type { LogEntry } from '../types'

/** Merge log entries: dedup by `seq` (existing wins), sorted ascending. Pure. */
export function mergeLog(existing: LogEntry[], incoming: LogEntry[]): LogEntry[] {
  const bySeq = new Map<number, LogEntry>()
  for (const x of existing) bySeq.set(x.seq, x)
  for (const x of incoming) if (!bySeq.has(x.seq)) bySeq.set(x.seq, x)
  return [...bySeq.values()].sort((a, b) => a.seq - b.seq)
}

const pad = (n: number) => String(n).padStart(2, '0')

/** Local-time HH:MM:SS from an ISO timestamp. */
export function formatLogTime(ts: string): string {
  const d = new Date(ts)
  if (Number.isNaN(d.getTime())) return '--:--:--'
  return `${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`
}

/** `key=value` pairs for the dimmed data column. */
export function formatLogData(data: Record<string, unknown> | null | undefined): string {
  if (!data) return ''
  return Object.entries(data)
    .map(([k, v]) => `${k}=${typeof v === 'object' && v !== null ? JSON.stringify(v) : String(v)}`)
    .join(' ')
}

export function formatLogLine(e: LogEntry): string {
  const data = formatLogData(e.data)
  return `${formatLogTime(e.ts)} ${e.level.toUpperCase()} ${(e.stage ?? '-').padEnd(12)} ${e.msg}${data ? ` ${data}` : ''}`
}

/** Number of error entries newer than the last seq the user has seen. */
export function unreadErrors(log: LogEntry[], seenSeq: number): number {
  return log.reduce((n, e) => (e.level === 'error' && e.seq > seenSeq ? n + 1 : n), 0)
}
