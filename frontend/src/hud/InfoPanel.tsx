import { useForge } from '../store'
import type { TabName } from '../store'
import { Panel } from './Panel'
import { PartsTab } from './tabs/PartsTab'
import { GuideTab } from './tabs/GuideTab'
import { AssessTab } from './tabs/AssessTab'
import { LearnTab } from './tabs/LearnTab'
import { PriorArtTab } from './tabs/PriorArtTab'
import { InventoryTab } from './tabs/InventoryTab'

const TABS: [TabName, string][] = [
  ['parts', 'PARTS'],
  ['guide', 'GUIDE'],
  ['assess', 'ASSESS'],
  ['learn', 'LEARN'],
  ['prior', 'PRIOR'],
  ['owned', 'OWNED'],
]

export function InfoPanel() {
  const tab = useForge((s) => s.tab)
  const setTab = useForge((s) => s.setTab)
  return (
    <Panel className="info">
      <div className="tabs">
        {TABS.map(([id, label]) => (
          <button key={id} className={`tab ${tab === id ? 'active' : ''}`} onClick={() => setTab(id)}>
            {label}
          </button>
        ))}
      </div>
      <div className="tabbody" key={tab}>
        {tab === 'parts' && <PartsTab />}
        {tab === 'guide' && <GuideTab />}
        {tab === 'assess' && <AssessTab />}
        {tab === 'learn' && <LearnTab />}
        {tab === 'prior' && <PriorArtTab />}
        {tab === 'owned' && <InventoryTab />}
      </div>
    </Panel>
  )
}
