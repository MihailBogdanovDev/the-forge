import type {
  CatalogEntry,
  Health,
  Inventory,
  LogEntry,
  Project,
  ProjectSummary,
  StageEvent,
} from './types'

const BASE = '/api'

async function json<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let detail = ''
    try {
      const body = await res.json()
      detail = typeof body?.detail === 'string' ? body.detail : JSON.stringify(body)
    } catch {
      /* ignore */
    }
    throw new Error(`${res.status} ${res.statusText}${detail ? ` — ${detail}` : ''}`)
  }
  return (await res.json()) as T
}

export const getHealth = () => fetch(`${BASE}/health`).then(json<Health>)
export const listProjects = () => fetch(`${BASE}/projects`).then(json<ProjectSummary[]>)
export const getProject = (id: string) => fetch(`${BASE}/projects/${id}`).then(json<Project>)
export const createProject = (prompt: string) =>
  fetch(`${BASE}/projects`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ prompt }),
  }).then(json<Project>)
export const stopProject = (id: string) =>
  fetch(`${BASE}/projects/${id}/stop`, { method: 'POST' }).then(json<{ stopping: boolean }>)
export const getLog = (id: string) => fetch(`${BASE}/projects/${id}/log`).then(json<LogEntry[]>)
export const retryProject = (id: string) =>
  fetch(`${BASE}/projects/${id}/retry`, { method: 'POST' }).then(json<Project>)
/** Re-run only the `models` stage (202; progress arrives over the normal SSE stream). */
export const rerunModels = (id: string): Promise<void> =>
  fetch(`${BASE}/projects/${id}/models`, { method: 'POST' }).then(async (res) => {
    if (!res.ok) await json(res) // throws with the backend's detail
  })
export const getModelCatalog = () => fetch(`${BASE}/partlib/catalog`).then(json<CatalogEntry[]>)
export const getInventory = () => fetch(`${BASE}/inventory`).then(json<Inventory>)
export const putInventory = (inv: Inventory) =>
  fetch(`${BASE}/inventory`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(inv),
  }).then(json<Inventory>)

export interface SubscribeHandlers {
  onProject: (p: Project) => void
  onStage: (e: StageEvent) => void
  onLog?: (e: LogEntry) => void
  onDone: () => void
  onError?: () => void
}

/** A log SSE payload may be the LogEntry itself (maybe with a "type":"log" field) or wrapped as {type, entry|log|data}. */
export function parseLogEvent(raw: unknown): LogEntry | null {
  if (!raw || typeof raw !== 'object') return null
  const o = raw as Record<string, unknown>
  const inner = [o.entry, o.log, o.data].find((v) => v && typeof v === 'object' && typeof (v as LogEntry).seq === 'number')
  const e = (inner ?? o) as Partial<LogEntry>
  if (typeof e.seq !== 'number' || typeof e.msg !== 'string') return null
  return {
    seq: e.seq,
    ts: e.ts ?? new Date().toISOString(),
    stage: e.stage ?? null,
    level: e.level ?? 'info',
    msg: e.msg,
    data: e.data ?? {},
  }
}

/** Subscribe to the SSE stream of a project run. Returns an unsubscribe function. */
export function subscribe(id: string, h: SubscribeHandlers): () => void {
  const es = new EventSource(`${BASE}/projects/${id}/events`)
  let closed = false
  const close = () => {
    closed = true
    es.close()
  }
  const parse = <T,>(ev: MessageEvent): T | null => {
    try {
      return JSON.parse(ev.data) as T
    } catch {
      return null
    }
  }
  es.addEventListener('project', (ev) => {
    const raw = parse<{ project?: Project } & Partial<Project>>(ev as MessageEvent)
    if (!raw) return
    // backend may send the Project directly or wrapped as {type, project}
    const p = (raw.project ?? raw) as Project
    if (p && p.id) h.onProject(p)
  })
  es.addEventListener('stage', (ev) => {
    const e = parse<StageEvent>(ev as MessageEvent)
    if (e) h.onStage(e)
  })
  es.addEventListener('log', (ev) => {
    const e = parseLogEvent(parse<unknown>(ev as MessageEvent))
    if (e) h.onLog?.(e)
  })
  es.addEventListener('done', () => {
    close()
    h.onDone()
  })
  es.addEventListener('error', (ev) => {
    // `error` is also the name of EventSource's connection-error event (no data).
    const data = (ev as MessageEvent).data
    if (data) {
      close()
      h.onDone()
    } else if (!closed && es.readyState === EventSource.CLOSED) {
      h.onError?.()
    }
  })
  return close
}
