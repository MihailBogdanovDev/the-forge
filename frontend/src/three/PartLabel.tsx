import { useEffect, useMemo, useRef } from 'react'
import { useFrame } from '@react-three/fiber'
import { BufferGeometry, CanvasTexture, Float32BufferAttribute, Line, LineBasicMaterial, MathUtils, SRGBColorSpace } from 'three'
import type { Sprite } from 'three'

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

interface LabelProps {
  text: string
  sub: string
  color: string
  hot: boolean
  /** height of the label's bottom edge above the origin */
  y: number
  /** where the leader line starts (height above origin); omit for no leader */
  anchorY?: number
  /** target visibility 0..1, polled every frame */
  visibility: () => number
}

/** Floating label rendered as a sprite (canvas texture), anchored with its bottom edge at (0, y, 0), with an optional leader line. */
export function PartLabel({ text, sub, color, hot, y, anchorY, visibility }: LabelProps) {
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

  const leader = useMemo(() => {
    if (anchorY == null) return null
    const g = new BufferGeometry()
    g.setAttribute('position', new Float32BufferAttribute([0, anchorY, 0, 0, y, 0], 3))
    const l = new Line(g, new LineBasicMaterial({ color, transparent: true, opacity: 0, depthTest: false, depthWrite: false, toneMapped: false }))
    l.frustumCulled = false
    return l
  }, [anchorY, y, color])
  useEffect(
    () => () => {
      leader?.geometry.dispose()
      ;(leader?.material as LineBasicMaterial | undefined)?.dispose()
    },
    [leader],
  )
  useEffect(() => {
    if (leader) leader.renderOrder = hot ? 39 : 19
  }, [leader, hot])

  const vis = useRef(visibility)
  vis.current = visibility
  const o = useRef(0)
  const sprite = useRef<Sprite>(null)
  useFrame((_, dt) => {
    o.current = MathUtils.damp(o.current, vis.current(), 8, dt)
    const on = o.current > 0.02
    if (sprite.current) {
      sprite.current.visible = on
      sprite.current.material.opacity = o.current
    }
    if (leader) {
      leader.visible = on
      ;(leader.material as LineBasicMaterial).opacity = o.current * 0.55
    }
  })

  const s = hot ? 0.07 : 0.05
  return (
    <>
      {leader && <primitive object={leader} />}
      <sprite ref={sprite} position={[0, y, 0]} center={[0.5, 0]} scale={[s * (W / H), s, 1]} renderOrder={hot ? 40 : 20}>
        <spriteMaterial map={tex} transparent opacity={0} depthTest={false} depthWrite={false} sizeAttenuation={false} toneMapped={false} />
      </sprite>
    </>
  )
}
