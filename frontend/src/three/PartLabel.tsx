import { useEffect, useMemo } from 'react'
import { CanvasTexture, SRGBColorSpace } from 'three'

const W = 512
const H = 128

function draw(canvas: HTMLCanvasElement, text: string, sub: string, color: string, hot: boolean) {
  const g = canvas.getContext('2d')
  if (!g) return
  g.clearRect(0, 0, W, H)
  const mono = "'JetBrains Mono', ui-monospace, Consolas, monospace"
  g.textBaseline = 'middle'
  // main row (bottom), sub row (top, only when hot)
  g.font = `700 34px ${mono}`
  const w1 = g.measureText(text.toUpperCase()).width
  g.font = `500 22px ${mono}`
  const w2 = hot && sub ? g.measureText(sub).width : 0
  const boxW = Math.min(W - 8, Math.max(w1, w2) + 36)
  const x0 = (W - boxW) / 2
  const y0 = hot && sub ? 8 : 62
  const y1 = H - 6
  g.fillStyle = hot ? 'rgba(20,70,100,0.85)' : 'rgba(2,10,18,0.72)'
  g.fillRect(x0, y0, boxW, y1 - y0)
  g.fillStyle = color
  g.fillRect(x0, y0, 5, y1 - y0)
  g.shadowColor = color
  g.shadowBlur = hot ? 14 : 8
  g.fillStyle = hot ? '#ffffff' : color
  g.font = `700 34px ${mono}`
  g.fillText(text.toUpperCase(), x0 + 20, H - 32)
  if (hot && sub) {
    g.shadowBlur = 0
    g.fillStyle = '#9fc4d8'
    g.font = `500 22px ${mono}`
    g.fillText(sub, x0 + 20, 34)
  }
}

/** Floating label rendered as a sprite (canvas texture), anchored with its bottom edge at the origin. */
export function PartLabel({ text, sub, color, hot, y }: { text: string; sub: string; color: string; hot: boolean; y: number }) {
  const { canvas, tex } = useMemo(() => {
    const c = document.createElement('canvas')
    c.width = W
    c.height = H
    const t = new CanvasTexture(c)
    t.colorSpace = SRGBColorSpace
    return { canvas: c, tex: t }
  }, [])

  useEffect(() => {
    let alive = true
    const render = () => {
      if (!alive) return
      draw(canvas, text, sub, color, hot)
      tex.needsUpdate = true
    }
    render()
    void document.fonts?.ready.then(render) // redraw once web fonts are in
    return () => {
      alive = false
    }
  }, [canvas, tex, text, sub, color, hot])

  useEffect(() => () => tex.dispose(), [tex])

  const s = 0.085
  return (
    <sprite position={[0, y, 0]} center={[0.5, 0]} scale={[s * (W / H), s, 1]} renderOrder={20}>
      <spriteMaterial map={tex} transparent depthTest={false} depthWrite={false} sizeAttenuation={false} toneMapped={false} />
    </sprite>
  )
}
