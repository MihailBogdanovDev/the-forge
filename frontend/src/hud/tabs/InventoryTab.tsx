import { useEffect, useState } from 'react'
import { getInventory, putInventory } from '../../api'
import type { InventoryItem } from '../../types'

export function InventoryTab() {
  const [items, setItems] = useState<InventoryItem[]>([])
  const [status, setStatus] = useState<'loading' | 'ready' | 'saving' | 'saved' | 'error'>('loading')
  const [err, setErr] = useState('')

  useEffect(() => {
    let live = true
    getInventory()
      .then((inv) => {
        if (!live) return
        setItems(inv?.items ?? [])
        setStatus('ready')
      })
      .catch((e: Error) => {
        if (!live) return
        setErr(e.message)
        setStatus('error')
      })
    return () => {
      live = false
    }
  }, [])

  const update = (i: number, patch: Partial<InventoryItem>) => {
    setItems((cur) => cur.map((it, k) => (k === i ? { ...it, ...patch } : it)))
    setStatus('ready')
  }
  const save = async () => {
    setStatus('saving')
    try {
      const clean = items.filter((i) => i.name.trim()).map((i) => ({ ...i, name: i.name.trim(), qty: Math.max(1, i.qty || 1) }))
      const out = await putInventory({ items: clean })
      setItems(out?.items ?? clean)
      setStatus('saved')
    } catch (e) {
      setErr((e as Error).message)
      setStatus('error')
    }
  }

  return (
    <div>
      <div className="section-h">Parts I own</div>
      <p className="muted" style={{ fontSize: 14, marginTop: 0 }}>
        The pipeline reuses these where suitable and excludes them from the total.
      </p>
      {status === 'loading' && <div className="empty"><div className="spinner" /></div>}
      {items.map((it, i) => (
        <div className="inv-row" key={i}>
          <input value={it.name} placeholder="part name" onChange={(e) => update(i, { name: e.target.value })} />
          <input type="number" min={1} value={it.qty} onChange={(e) => update(i, { qty: parseInt(e.target.value, 10) || 1 })} />
          <input value={it.notes} placeholder="notes" onChange={(e) => update(i, { notes: e.target.value })} />
          <button className="icon-btn" onClick={() => setItems((c) => c.filter((_, k) => k !== i))} aria-label="remove">✕</button>
        </div>
      ))}
      {status !== 'loading' && items.length === 0 && status !== 'error' && <div className="empty" style={{ padding: 16 }}>Nothing yet. Add what is in your parts box.</div>}
      <div style={{ display: 'flex', gap: 8, marginTop: 10 }}>
        <button className="btn small" onClick={() => { setItems((c) => [...c, { name: '', qty: 1, notes: '' }]); setStatus('ready') }}>+ ADD</button>
        <button className="btn small" onClick={save} disabled={status === 'saving' || status === 'loading'}>
          {status === 'saving' ? 'SAVING…' : 'SAVE'}
        </button>
        {status === 'saved' && <span className="chip static green" style={{ alignSelf: 'center' }}>saved</span>}
      </div>
      {status === 'error' && <div className="error-box">Inventory: {err}</div>}
    </div>
  )
}
