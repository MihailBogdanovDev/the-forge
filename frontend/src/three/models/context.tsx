import { SphereGeometry } from 'three'
import type { Builder } from './kit'
import { defineModel } from './kit'

function leaf(b: Builder, x: number, y: number, z: number, len: number, ry: number, tilt: number) {
  const g = new SphereGeometry(len / 2, 10, 6)
  g.scale(1, 0.14, 0.42)
  b.geo('plastic_color', g, [x, y, z], { hint: 'green', ry, rz: tilt })
}

/** Terracotta pot (tapered), soil disc and a small plant. Scenery. */
export const PlantPot = defineModel((b) => {
  const { w, h, d } = b
  const R = Math.min(w, d) / 2
  const y0 = b.y0
  const potH = h * 0.62
  b.cyl('plastic_color', R * 0.7, potH * 0.86, [0, y0 + (potH * 0.86) / 2, 0], { rTop: R * 0.94, seg: 32, hint: 'amber' })
  b.cyl('plastic_color', R, potH * 0.14, [0, y0 + potH * 0.86 + (potH * 0.14) / 2, 0], { seg: 32, hint: 'amber' })
  b.cyl('soil', R * 0.9, potH * 0.04, [0, y0 + potH * 0.97, 0], { seg: 28 })
  // plant
  const top = y0 + potH
  const stem = Math.max(b.y0 + b.h - top - R * 0.1, 0)
  if (stem > 0.5) {
    b.cyl('plastic_color', Math.max(R * 0.025, 0.4), stem, [0, top + stem / 2, 0], { seg: 6, hint: 'green' })
    const L = Math.min(R * 0.9, stem * 0.9)
    for (let i = 0; i < 6; i++) {
      const a = (i / 6) * Math.PI * 2
      const yy = top + stem * (0.55 + 0.4 * (i / 5))
      leaf(b, Math.cos(a) * L * 0.45, yy, -Math.sin(a) * L * 0.45, L, a, 0.35)
    }
  }
})

/** Translucent water tank: glass box, water volume, white rim and base. Scenery. */
export const WaterTank = defineModel((b) => {
  const { w, h, d } = b
  const y0 = b.y0
  const wall = Math.min(2, Math.min(w, d) * 0.04)
  const base = h * 0.04
  b.box('plastic_white', [w, base, d], [0, y0 + base / 2, 0])
  b.box('glass', [w, h - base, d], [0, y0 + base + (h - base) / 2, 0])
  const wh = (h - base) * 0.68
  b.box('water', [w - 2 * wall, wh, d - 2 * wall], [0, y0 + base + wh / 2, 0])
  const rim = Math.min(3, w * 0.05)
  const rh = h * 0.035
  const ty = y0 + h - rh / 2
  b.box('plastic_white', [w, rh, rim], [0, ty, -d / 2 + rim / 2])
  b.box('plastic_white', [w, rh, rim], [0, ty, d / 2 - rim / 2])
  b.box('plastic_white', [rim, rh, d], [-w / 2 + rim / 2, ty, 0])
  b.box('plastic_white', [rim, rh, d], [w / 2 - rim / 2, ty, 0])
})
