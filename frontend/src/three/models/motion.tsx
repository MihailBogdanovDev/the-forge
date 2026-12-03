import { defineModel } from './kit'

/** Mini submersible pump: cylindrical body (axis Z), outlet nozzle on top, two leads out of the rear. */
export const PumpSubmersible = defineModel((b) => {
  const { w, h, d } = b
  const R = Math.min(w, h * 0.8) / 2
  const lead = d * 0.18
  const bodyLen = d - lead
  const cz = lead / 2
  const cy = b.y0 + R
  b.cyl('plastic_black', R, bodyLen, [0, cy, cz], { axis: 'z', seg: 28 })
  b.cyl('plastic_color', R * 1.04, bodyLen * 0.22, [0, cy, cz + bodyLen * 0.38], { axis: 'z', seg: 28 })
  // inlet grille ring on the front cap
  b.cyl('plastic_white', R * 0.55, 0.3, [0, cy, d / 2 - 0.1], { axis: 'z', seg: 18 })
  // outlet nozzle
  const nr = Math.max(R * 0.28, 0.6)
  const nh = Math.max(b.y0 + b.h - (cy + R * 0.9), nr)
  b.cyl('plastic_color', nr, nh, [0, cy + R * 0.9 + nh / 2 - 0.2, cz + bodyLen * 0.2], { seg: 14 })
  b.cyl('plastic_color', nr * 1.25, nh * 0.18, [0, cy + R * 0.9 + nh - nh * 0.09, cz + bodyLen * 0.2], { seg: 14 })
  // leads
  const wr = Math.max(Math.min(R * 0.1, 0.9), 0.3)
  b.cyl('plastic_color', wr, lead + 0.4, [-R * 0.3, cy, -d / 2 + lead / 2], { axis: 'z', seg: 8, hint: 'red' })
  b.cyl('plastic_black', wr, lead + 0.4, [R * 0.3, cy, -d / 2 + lead / 2], { axis: 'z', seg: 8 })
})

/** Brushed DC motor: metal can, black end cap with solder tabs, front boss and shaft along X. */
export const DcMotor = defineModel(
  (b) => {
    const { w, h, d } = b
    const r = Math.min(h, d) / 2
    b.cyl('plastic_black', r, w * 0.12, [-w * 0.33 + 0.0, 0, 0], { axis: 'x', seg: 28 })
    b.cyl('metal', r, w * 0.58, [-w * 0.04, 0, 0], { axis: 'x', seg: 28 })
    b.cyl('metal', r * 0.38, w * 0.07, [w * 0.285, 0, 0], { axis: 'x', seg: 16 })
    b.cyl('metal', r * 0.13, w * 0.18, [w * 0.41, 0, 0], { axis: 'x', seg: 10 })
    for (const s of [-1, 1]) b.box('metal', [w * 0.06, Math.max(r * 0.16, 0.4), Math.max(r * 0.3, 0.8)], [-w * 0.47, 0, s * r * 0.4])
    if (b.detail) b.box('plastic_white', [w * 0.3, 0.05, Math.max(r * 0.3, 0.5)], [-w * 0.04, r * 1.0, 0])
  },
  { orient: 'x' },
)

/** SG90 micro servo: blue body, mounting ears, white gear housing and horn, three-wire lead. */
export const ServoSg90 = defineModel(
  (b) => {
    const { w, h, d } = b
    const y0 = b.y0
    const bw = w * 0.69
    const bx = w * 0.5 - bw / 2 - w * 0.0 - w * 0.02
    const bodyH = h * 0.62
    b.box('plastic_color', [bw, bodyH, d], [bx - w * 0.04, y0 + bodyH / 2, 0], { hint: 'cyan' })
    // ears
    b.box('plastic_color', [w * 0.96, h * 0.07, d * 0.98], [0, y0 + bodyH * 0.72, 0], { hint: 'cyan' })
    if (b.detail) for (const s of [-1, 1]) b.cyl('chip', Math.min(d * 0.12, 1.2), h * 0.075, [s * w * 0.46, y0 + bodyH * 0.72, 0], { seg: 8 })
    // gear housing + horn
    const ax = bx - w * 0.04 + bw / 2 - d / 2
    b.cyl('plastic_color', d * 0.5, h * 0.1, [ax - 0.0, y0 + bodyH + h * 0.05, 0], { seg: 20, hint: 'cyan' })
    b.cyl('plastic_color', d * 0.26, h * 0.12, [ax - d * 0.3, y0 + bodyH + h * 0.04, 0], { seg: 14, hint: 'cyan' })
    b.cyl('plastic_white', d * 0.28, h * 0.08, [ax, y0 + bodyH + h * 0.1 + h * 0.04, 0], { seg: 14 })
    b.box('plastic_white', [w * 0.42, h * 0.04, d * 0.2], [ax - w * 0.1, y0 + bodyH + h * 0.1 + h * 0.07, 0])
    // wires exit at -X
    const wr = Math.max(d * 0.07, 0.4)
    const wl = w * 0.12
    ;(['plastic_black', 'plastic_color', 'plastic_color'] as const).forEach((role, i) => {
      b.cyl(role, wr, wl, [-w * 0.5 + wl / 2, y0 + bodyH * 0.25, (i - 1) * wr * 2.4], {
        axis: 'x',
        seg: 6,
        hint: i === 1 ? 'red' : 'amber',
      })
    })
  },
  { orient: 'x' },
)
