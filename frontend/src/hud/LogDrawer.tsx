import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react'
import { useForge } from '../store'
import { STAGES, STAGE_LABELS } from '../types'
import type { StageName } from '../types'
import { formatLogData, formatLogLine, formatLogTime } from './logFormat'

const STICK_PX = 28

/** true when keyboard focus is somewhere the user is typing */
function isTyping(t: EventTarget | null): boolean {
  const el = t as HTMLElement | null
  if (!el || !el.tagName) return false
  return el.tagName === 'INPUT' || el.tagName === 'TEXTAREA' || el.tagName === 'SELECT' || el.isContentEditable
}

export function LogDrawer() {
  const log = useForge((s) => s.log)
  const open = useForge((s) => s.logOpen)
  const setOpen = useForge((s) => s.setLogOpen)
  const markSeen = useForge((s) => s.markLogSeen)
  const stages = useForge((s) => s.project?.stages)
  const [filter, setFilter] = useState<string>('all')
  const [stick, setStick] = useState(true)
  const [copied, setCopied] = useState(false)
  const body = useRef<HTMLDivElement>(null)

  // L toggles the drawer, but never while typing
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key.toLowerCase() !== 'l' || e.ctrlKey || e.metaKey || e.altKey || isTyping(e.target)) return
      e.preventDefault()
      setOpen(!useForge.getState().logOpen)
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [setOpen])

  const present = useMemo(() => {
    const seen = new Set(log.map((e) => e.stage).filter(Boolean) as string[])
    return STAGES.filter((s) => seen.has(s))
  }, [log])
  const shown = useMemo(() => (filter === 'all' ? log : log.filter((e) => e.stage === filter)), [log, filter])

  useEffect(() => {
    if (open) markSeen()
  }, [open, log, markSeen])

  const scrollToEnd = useCallback(() => {
    const el = body.current
    if (el) el.scrollTop = el.scrollHeight
  }, [])
  useLayoutEffect(() => {
    if (open && stick) scrollToEnd()
  }, [shown, open, stick, scrollToEnd])

  const onScroll = () => {
    const el = body.current
    if (!el) return
    setStick(el.scrollHeight - el.scrollTop - el.clientHeight < STICK_PX)
  }

  const copy = () => {
    const text = shown.map(formatLogLine).join('\n')
    void navigator.clipboard
      ?.writeText(text)
      .then(() => {
        setCopied(true)
        setTimeout(() => setCopied(false), 1400)
      })
      .catch(() => {})
  }

  const stageClass = (name: string | null) => (name && stages?.[name as StageName]?.state) || 'pending'

  return (
    <div className={`log-drawer ${open ? 'open' : ''}`} aria-hidden={!open}>
      <div className="log-head">
        <span className="log-title">▤ MISSION LOG</span>
        <div className="log-chips" onWheel={(e) => void (e.currentTarget.scrollLeft += e.deltaY)}>
          <button className={`chip-btn ${filter === 'all' ? 'on' : ''}`} onClick={() => setFilter('all')}>
            ALL
          </button>
          {present.map((s) => (
            <button key={s} className={`chip-btn st-${stageClass(s)} ${filter === s ? 'on' : ''}`} onClick={() => setFilter(s)}>
              {STAGE_LABELS[s]}
            </button>
          ))}
        </div>
        <span className="spacer" />
        <button className="btn small" onClick={copy} disabled={shown.length === 0}>
          {copied ? '✔ COPIED' : '⧉ COPY LOG'}
        </button>
        <button
          className="icon-x"
          onClick={() => {
            // on phones the log is its own view: closing it returns to 3D
            const { mobileView, setMobileView } = useForge.getState()
            if (mobileView === 'log' && window.matchMedia('(max-width: 760px)').matches) setMobileView('3d')
            else setOpen(false)
          }}
          aria-label="Close log" title="Close (L)">
          ✕
        </button>
      </div>
      <div className="log-body" ref={body} onScroll={onScroll}>
        {shown.length === 0 && <div className="log-empty">No log lines yet. They appear here live while a run is in progress.</div>}
        {shown.map((e) => {
          const data = formatLogData(e.data)
          return (
            <div key={e.seq} className={`log-row lv-${e.level}`}>
              <span className="lt">{formatLogTime(e.ts)}</span>
              <span className={`ls st-${stageClass(e.stage)}`}>{e.stage ? (STAGE_LABELS[e.stage as StageName] ?? e.stage) : 'pipeline'}</span>
              <span className="lm">
                {e.msg}
                {data && <span className="ld"> {data}</span>}
              </span>
            </div>
          )
        })}
      </div>
      {open && !stick && (
        <button
          className="log-live"
          onClick={() => {
            setStick(true)
            scrollToEnd()
          }}
        >
          ↓ live
        </button>
      )}
    </div>
  )
}
