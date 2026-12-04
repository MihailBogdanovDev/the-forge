import { create } from 'zustand'
import * as api from './api'
import { mergeLog } from './hud/logFormat'
import type { Health, LogEntry, Project, ProjectSummary, RenderMode, StageEvent } from './types'

const RENDER_KEY = 'forge.renderMode'
function loadRenderMode(): RenderMode {
  try {
    return globalThis.localStorage?.getItem(RENDER_KEY) === 'real' ? 'real' : 'holo'
  } catch {
    return 'holo'
  }
}

export type TabName = 'parts' | 'guide' | 'assess' | 'learn' | 'prior' | 'owned'
export type MobileView = 'build' | '3d' | 'info' | 'log'

interface ForgeState {
  health: Health | null
  projects: ProjectSummary[]
  project: Project | null
  error: string | null
  selectedPartId: string | null
  hoveredPartId: string | null
  explode: number
  /** guide step number being shown in the 3D view (parts animate to that step's state), or null */
  stepView: number | null
  showEnclosure: boolean
  autoRotate: boolean
  tab: TabName
  renderMode: RenderMode
  xray: boolean
  log: LogEntry[]
  logOpen: boolean
  /** highest log seq the user has seen (drawer open); drives the unread-error badge */
  logSeenSeq: number
  /** which full-screen view is shown on phones (<= 760px); ignored on desktop */
  mobileView: MobileView

  init: () => Promise<void>
  refreshProjects: () => Promise<void>
  openProject: (id: string) => Promise<void>
  forge: (prompt: string) => Promise<void>
  stop: () => Promise<void>
  retry: () => Promise<void>
  rerunModels: () => Promise<void>
  loadProject: (p: Project, log?: LogEntry[]) => void
  setRenderMode: (m: RenderMode) => void
  setXray: (v: boolean) => void
  setLogOpen: (v: boolean) => void
  setMobileView: (v: MobileView) => void
  markLogSeen: () => void
  addLog: (e: LogEntry) => void
  selectPart: (id: string | null) => void
  hoverPart: (id: string | null) => void
  setExplode: (v: number) => void
  setStepView: (n: number | null) => void
  setShowEnclosure: (v: boolean) => void
  setAutoRotate: (v: boolean) => void
  setTab: (t: TabName) => void
}

let unsub: (() => void) | null = null

export const useForge = create<ForgeState>((set, get) => {
  const watch = (id: string) => {
    unsub?.()
    unsub = api.subscribe(id, {
      onProject: (p) => {
        if (get().project?.id === p.id) set({ project: p })
      },
      onLog: (e) => {
        if (get().project?.id === id) set((s) => ({ log: mergeLog(s.log, [e]) }))
      },
      onStage: (e: StageEvent) => {
        const cur = get().project
        if (!cur || !e.stage) return
        const { stage, state, message, started_at, finished_at, usage, attempt } = e
        set({
          project: {
            ...cur,
            stages: {
              ...cur.stages,
              [stage]: { state, message: message ?? '', started_at: started_at ?? null, finished_at: finished_at ?? null, ...(usage !== undefined ? { usage } : {}), ...(attempt !== undefined ? { attempt } : {}) },
            },
          },
        })
      },
      onDone: () => {
        unsub = null
        // pull final state (status flips from running to done/error)
        api
          .getProject(id)
          .then((p) => {
            if (get().project?.id === id) set({ project: p })
          })
          .catch(() => {})
        get().refreshProjects()
      },
      onError: () => {
        // connection dropped; fall back to a fetch so we never hang on "running"
        api
          .getProject(id)
          .then((p) => {
            if (get().project?.id === id) set({ project: p })
          })
          .catch(() => {})
      },
    })
  }

  const loadLog = (id: string) => {
    api
      .getLog(id)
      .then((entries) => {
        if (get().project?.id === id) set((s) => ({ log: mergeLog(s.log, entries) }))
      })
      .catch(() => {})
  }

  return {
    health: null,
    projects: [],
    project: null,
    error: null,
    selectedPartId: null,
    hoveredPartId: null,
    explode: 0,
    stepView: null,
    showEnclosure: true,
    autoRotate: true,
    tab: 'parts',
    renderMode: loadRenderMode(),
    xray: false,
    log: [],
    logOpen: false,
    logSeenSeq: 0,
    mobileView: 'build',

    init: async () => {
      try {
        set({ health: await api.getHealth() })
      } catch {
        set({ error: 'Backend unreachable on /api — start it with: uv run uvicorn forge.app:app --port 8000' })
      }
      await get().refreshProjects()
    },
    refreshProjects: async () => {
      try {
        set({ projects: await api.listProjects() })
      } catch {
        /* backend offline: leave list as is */
      }
    },
    openProject: async (id) => {
      try {
        const p = await api.getProject(id)
        set({ project: p, selectedPartId: null, hoveredPartId: null, explode: 0, stepView: null, error: null, log: [], logSeenSeq: 0 })
        unsub?.()
        unsub = null
        loadLog(id)
        if (p.status === 'running') watch(id)
      } catch (e) {
        set({ error: `Could not open project: ${(e as Error).message}` })
      }
    },
    forge: async (prompt) => {
      const text = prompt.trim()
      if (!text) return
      try {
        const p = await api.createProject(text)
        set({ project: p, selectedPartId: null, hoveredPartId: null, explode: 0, stepView: null, error: null, tab: 'parts', log: [], logSeenSeq: 0 })
        watch(p.id)
        loadLog(p.id)
        get().refreshProjects()
      } catch (e) {
        set({ error: `Could not start project: ${(e as Error).message}` })
      }
    },
    stop: async () => {
      const id = get().project?.id
      if (!id) return
      try {
        await api.stopProject(id)
        // the run's SSE stream delivers the final "stopped" state
      } catch (e) {
        // 409: it already finished; refresh so the UI stops showing "running"
        api
          .getProject(id)
          .then((p) => {
            if (get().project?.id === id) set({ project: p })
          })
          .catch(() => set({ error: `Could not stop project: ${(e as Error).message}` }))
      }
    },
    retry: async () => {
      const id = get().project?.id
      if (!id) return
      try {
        const p = await api.retryProject(id)
        if (get().project?.id !== id) return
        set({ project: p, error: null })
        watch(id)
        loadLog(id)
        get().refreshProjects()
      } catch (e) {
        // 409: already running; resync instead of showing a stale state
        api
          .getProject(id)
          .then((p) => {
            if (get().project?.id === id) {
              set({ project: p })
              if (p.status === 'running') watch(id)
            }
          })
          .catch(() => {})
        set({ error: `Could not retry: ${(e as Error).message}` })
      }
    },
    rerunModels: async () => {
      const id = get().project?.id
      if (!id) return
      try {
        await api.rerunModels(id)
        const p = await api.getProject(id)
        if (get().project?.id !== id) return
        set({ project: p, error: null })
        if (p.status === 'running') watch(id)
        loadLog(id)
      } catch (e) {
        set({ error: `Could not re-run models: ${(e as Error).message}` })
      }
    },
    loadProject: (p, log = []) => {
      unsub?.()
      unsub = null
      set({ project: p, selectedPartId: null, hoveredPartId: null, explode: 0, stepView: null, log: mergeLog([], log), logSeenSeq: 0 })
    },
    setRenderMode: (m) => {
      try {
        globalThis.localStorage?.setItem(RENDER_KEY, m)
      } catch {
        /* storage unavailable */
      }
      set({ renderMode: m })
    },
    setXray: (v) => set({ xray: v }),
    setLogOpen: (v) => {
      set((s) => ({ logOpen: v, logSeenSeq: v ? (s.log.at(-1)?.seq ?? s.logSeenSeq) : s.logSeenSeq }))
    },
    setMobileView: (v) => {
      set({ mobileView: v })
      get().setLogOpen(v === 'log')
    },
    markLogSeen: () => set((s) => ({ logSeenSeq: s.log.at(-1)?.seq ?? s.logSeenSeq })),
    addLog: (e) => set((s) => ({ log: mergeLog(s.log, [e]) })),
    selectPart: (id) => set((s) => ({ selectedPartId: s.selectedPartId === id ? null : id })),
    hoverPart: (id) => set({ hoveredPartId: id }),
    // moving the slider leaves step view
    setExplode: (v) => set({ explode: Math.min(1, Math.max(0, v)), stepView: null }),
    setStepView: (n) => set({ stepView: n }),
    setShowEnclosure: (v) => set({ showEnclosure: v }),
    setAutoRotate: (v) => set({ autoRotate: v }),
    setTab: (t) => set({ tab: t }),
  }
})
