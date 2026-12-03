import type {
  Health,
  Inventory,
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
  onDone: () => void
  onError?: () => void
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
