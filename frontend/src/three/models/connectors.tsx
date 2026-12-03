import { CatmullRomCurve3, TubeGeometry, Vector3 } from 'three'
import { clamp, defineModel } from './kit'

/** Screw terminal block, 2-6 poles (one per 5.08 mm). */
export const TerminalBlock = defineModel(
  (b) => {
    const { w, h, d } = b
    const y0 = b.y0
    const n = clamp(Math.round(w / 5.08), 2, 8)
    const pitch = w / n
    const bh = h * 0.78
    b.box('plastic_color', [w, bh, d], [0, y0 + bh / 2, 0], { hint: 'green' })
    b.box('plastic_color', [w, h * 0.15, d * 0.5], [0, y0 + bh + h * 0.075, -d * 0.2], { hint: 'green' })
    const r = Math.min(pitch, d) * 0.28
    for (let i = 0; i < n; i++) {
      const x = -w / 2 + pitch * (i + 0.5)
      b.cyl('metal', r, h * 0.08, [x, y0 + h * 0.96, -d * 0.2], { seg: 12 })
      b.box('chip', [r * 1.6, 0.1, Math.max(r * 0.3, 0.25)], [x, y0 + h * 1.0 - 0.02, -d * 0.2], { ry: 0.6 })
      b.box('chip', [pitch * 0.55, bh * 0.4, 0.3], [x, y0 + bh * 0.5, d / 2 + 0.01])
      b.box('metal', [Math.max(pitch * 0.12, 0.5), 3, 0.5], [x, y0 - 0.0 + 0.1, 0])
    }
  },
  { orient: 'x' },
)

/** JST-PH style plug: white housing with pins visible, red/black wires leaving the back. */
export const JstConnector = defineModel(
  (b) => {
    const { w, h, d } = b
    const y0 = b.y0
    const hw = w * 0.55
    const hx = -w / 2 + hw / 2
    b.box('plastic_white', [hw, h, d], [hx, 0, 0])
    b.box('chip', [hw * 0.8, h * 0.45, d * 0.5], [hx - hw * 0.08, y0 + h * 0.7, 0])
    for (const s of [-1, 1]) b.box('metal', [hw * 0.7, Math.max(h * 0.08, 0.2), Math.max(d * 0.1, 0.25)], [hx - hw * 0.1, y0 + h * 0.68, s * d * 0.22])
    const wr = clamp(Math.min(h, d) * 0.1, 0.25, 1)
    const wl = w - hw
    b.cyl('plastic_color', wr, wl + 0.3, [w / 2 - wl / 2, 0, -d * 0.22], { axis: 'x', seg: 6, hint: 'red' })
    b.cyl('plastic_black', wr, wl + 0.3, [w / 2 - wl / 2, 0, d * 0.22], { axis: 'x', seg: 6 })
  },
  { orient: 'x' },
)

/** Bundle of three insulated wires (red, black, amber) with stripped copper ends. */
export const WireBundle = defineModel(
  (b) => {
    const { w, h, d } = b
    const r = clamp(Math.min(h, d) * 0.18, 0.4, 1.6)
    const end = Math.min(3, w * 0.06)
    const specs = [
      { role: 'plastic_color' as const, hint: 'red' as const, o: -1 },
      { role: 'plastic_black' as const, hint: undefined, o: 0 },
      { role: 'plastic_color' as const, hint: 'amber' as const, o: 1 },
    ]
    for (const s of specs) {
      const amp = Math.max(d / 2 - r, 0)
      const pts = [0, 0.25, 0.5, 0.75, 1].map((t) => {
        const x = -w / 2 + end + (w - 2 * end) * t
        return new Vector3(x, b.y0 + r + Math.sin(t * Math.PI) * Math.max(h - 2 * r, 0) * 0.5 + s.o * r * 0.3, amp * 0.5 * Math.sin(t * Math.PI * 2) + s.o * r * 1.6)
      })
      b.geo(s.role, new TubeGeometry(new CatmullRomCurve3(pts), 28, r, 8, false), [0, 0, 0], { hint: s.hint })
      for (const e of [-1, 1]) {
        const p = pts[e < 0 ? 0 : 4]
        b.cyl('copper', r * 0.5, end + 0.2, [p.x + (e * end) / 2, p.y, p.z], { axis: 'x', seg: 6 })
      }
    }
  },
  { orient: 'x' },
)

/** Clear silicone tubing arching through the part box, with water inside. */
export const Tubing = defineModel(
  (b) => {
    const { w, h, d } = b
    const r = clamp(Math.min(h, d) * 0.3, 0.8, 4)
    const amp = Math.max(d / 2 - r, 0)
    const pts = [0, 0.2, 0.4, 0.6, 0.8, 1].map((t) => new Vector3(-w / 2 + r + (w - 2 * r) * t, b.y0 + r + Math.sin(t * Math.PI) * Math.max(h - 2 * r, 0), amp * Math.sin(t * Math.PI * 2) * 0.9))
    const curve = new CatmullRomCurve3(pts)
    b.geo('glass', new TubeGeometry(curve, 40, r, 10, false), [0, 0, 0])
    b.geo('water', new TubeGeometry(curve, 40, r * 0.62, 8, false), [0, 0, 0])
  },
  { orient: 'x' },
)
