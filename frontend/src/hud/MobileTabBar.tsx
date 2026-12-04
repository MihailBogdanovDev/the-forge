import { useForge } from '../store'
import type { MobileView } from '../store'
import { unreadErrors } from './logFormat'

const VIEWS: [MobileView, string, string][] = [
  ['build', '◢', 'BUILD'],
  ['3d', '◈', '3D'],
  ['info', '▦', 'INFO'],
  ['log', '▤', 'LOG'],
]

/** Bottom tab bar for phones; hidden on desktop by CSS. */
export function MobileTabBar() {
  const view = useForge((s) => s.mobileView)
  const setView = useForge((s) => s.setMobileView)
  // same count as the desktop LOG button in BottomBar
  const unread = useForge((s) => (s.logOpen ? 0 : unreadErrors(s.log, s.logSeenSeq)))
  return (
    <nav className="mobile-tabs" aria-label="Views">
      {VIEWS.map(([id, glyph, label]) => (
        <button key={id} className={`mtab ${view === id ? 'active' : ''}`} aria-pressed={view === id} onClick={() => setView(id)}>
          <span className="g">{glyph}</span>
          <span className="l">{label}</span>
          {id === 'log' && unread > 0 && <span className="err-badge">{unread}</span>}
        </button>
      ))}
    </nav>
  )
}
