import { create } from 'zustand'
import * as api from './api'
import type { Health, Project, ProjectSummary, StageEvent } from './types'

export type TabName = 'parts' | 'guide' | 'assess' | 'learn' | 'prior' | 'owned'

interface ForgeState {
  health: Health | null
  projects: ProjectSummary[]
  project: Project | null
  error: string | null
  selectedPartId: string | null
  hoveredPartId: string | null
  explode: number
  showEnclosure: boolean
  autoRotate: boolean
  tab: TabName

  init: () => Promise<void>
  refreshProjects: () => Promise<void>
  openProject: (id: string) => Promise<void>
  forge: (prompt: string) => Promise<void>
  stop: () => Promise<void>
  loadProject: (p: Project) => void
  selectPart: (id: string | null) => void
  hoverPart: (id: string | null) => void
  setExplode: (v: number) => void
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
      onStage: (e: StageEvent) => {
        const cur = get().project
        if (!cur || !e.stage) return
        const { stage, state, message, started_at, finished_at } = e
        set({
          project: {
            ...cur,
            stages: {
              ...cur.stages,
              [stage]: { state, message: message ?? '', started_at: started_at ?? null, finished_at: finished_at ?? null },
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

  return {
    health: null,
    projects: [],
    project: null,
    error: null,
    selectedPartId: null,
    hoveredPartId: null,
    explode: 0,
    showEnclosure: true,
    autoRotate: true,
    tab: 'parts',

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
        set({ project: p, selectedPartId: null, hoveredPartId: null, explode: 0, error: null })
        unsub?.()
        unsub = null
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
        set({ project: p, selectedPartId: null, hoveredPartId: null, explode: 0, error: null, tab: 'parts' })
        watch(p.id)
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
    loadProject: (p) => {
      unsub?.()
      unsub = null
      set({ project: p, selectedPartId: null, hoveredPartId: null, explode: 0 })
    },
    selectPart: (id) => set((s) => ({ selectedPartId: s.selectedPartId === id ? null : id })),
    hoverPart: (id) => set({ hoveredPartId: id }),
    setExplode: (v) => set({ explode: Math.min(1, Math.max(0, v)) }),
    setShowEnclosure: (v) => set({ showEnclosure: v }),
    setAutoRotate: (v) => set({ autoRotate: v }),
    setTab: (t) => set({ tab: t }),
  }
})
