import { defineModel, elecCap } from './kit'

/** TO-220 MOSFET standing upright: black body, metal tab with mounting hole behind it, three leads. */
export const MosfetTo220 = defineModel((b) => {
  const { w, h, d } = b
  const legH = h * 0.3
  const bodyH = h * 0.4
  const tabH = h * 0.3
  const y0 = b.y0
  const dz = d * 0.14
  b.box('metal', [w, bodyH + tabH, dz], [0, y0 + legH + (bodyH + tabH) / 2, -d / 2 + dz / 2])
  b.box('plastic_black', [w, bodyH, d - dz], [0, y0 + legH + bodyH / 2, dz / 2])
  b.cyl('chip', Math.min(w * 0.1, tabH * 0.3), dz * 1.05, [0, y0 + legH + bodyH + tabH * 0.5, -d / 2 + dz / 2], { axis: 'z', seg: 12 })
  const pitch = w * 0.34
  for (const i of [-1, 0, 1]) {
    b.box('metal', [Math.max(w * 0.07, 0.4), legH + 0.2, Math.max(d * 0.1, 0.3)], [i * pitch, y0 + legH / 2, dz / 2])
  }
  if (b.detail) b.box('plastic_white', [w * 0.5, 0.04, (d - dz) * 0.3], [0, y0 + legH + bodyH + 0.02, dz / 2])
})

/** Axial resistor: tan body with four colour bands and thin leads along X. */
export const Resistor = defineModel(
  (b) => {
    const { w, h, d } = b
    const r = Math.min(h, d) / 2
    const lead = Math.max(Math.min(r * 0.18, 0.4), 0.15)
    b.cyl('metal', lead, w, [0, 0, 0], { axis: 'x', seg: 6 })
    const bl = w * 0.46
    b.cyl('ceramic', r, bl, [0, 0, 0], { axis: 'x', seg: 18 })
    b.cyl('ceramic', r * 0.8, bl * 1.1, [0, 0, 0], { axis: 'x', seg: 14 })
    const hints = ['amber', 'violet', 'red', 'amber'] as const
    hints.forEach((hint, i) => {
      const x = -bl * 0.36 + i * (i === 3 ? bl * 0.26 : bl * 0.2)
      b.cyl('plastic_color', r * 1.04, bl * 0.07, [x, 0, 0], { axis: 'x', seg: 18, hint })
    })
  },
  { orient: 'x' },
)

/** Axial diode: black glass body, silver cathode band, leads. */
export const Diode = defineModel(
  (b) => {
    const { w, h, d } = b
    const r = Math.min(h, d) / 2
    b.cyl('metal', Math.max(Math.min(r * 0.2, 0.4), 0.15), w, [0, 0, 0], { axis: 'x', seg: 6 })
    const bl = w * 0.4
    b.cyl('plastic_black', r, bl, [0, 0, 0], { axis: 'x', seg: 16 })
    b.cyl('metal', r * 1.04, bl * 0.14, [bl * 0.36, 0, 0], { axis: 'x', seg: 16 })
  },
  { orient: 'x' },
)

/** Radial electrolytic capacitor: dark sleeve with silver stripe and two leads. */
export const CapacitorElectrolytic = defineModel((b) => {
  const { w, h, d } = b
  const r = Math.min(w, d) / 2
  const leg = h * 0.22
  const body = h - leg
  elecCap(b, 0, 0, b.y0 + leg, r, body)
  for (const s of [-1, 1]) b.cyl('metal', Math.max(r * 0.07, 0.18), leg + 0.2, [s * r * 0.4, b.y0 + leg / 2, 0], { seg: 6 })
})

/** 5 mm LED: coloured dome (colour hint), flange, two leads. */
export const Led5mm = defineModel((b) => {
  const { w, h, d } = b
  const r = Math.min(w, d) / 2
  const leg = h * 0.35
  const y0 = b.y0
  for (const s of [-1, 1]) b.box('metal', [Math.max(r * 0.16, 0.25), leg + 0.2, Math.max(r * 0.16, 0.25)], [s * r * 0.36, y0 + leg / 2, 0])
  const rest = h - leg
  b.cyl('plastic_color', r * 1.12, rest * 0.08, [0, y0 + leg + rest * 0.04, 0], { seg: 18 })
  const cylH = rest * 0.45
  b.cyl('plastic_color', r, cylH, [0, y0 + leg + rest * 0.08 + cylH / 2, 0], { seg: 18 })
  b.sph('plastic_color', r, [0, y0 + leg + rest * 0.08 + cylH, 0], { seg: 18, sy: Math.min(1, (rest * 0.47) / r) })
  b.box('metal', [r * 0.2, cylH * 0.7, r * 0.9], [r * 0.2, y0 + leg + rest * 0.08 + cylH * 0.45, 0])
})

/** 6 mm tactile push button: black base, metal frame, round cap, four legs. */
export const PushButton = defineModel((b) => {
  const { w, h, d } = b
  const leg = h * 0.18
  const y0 = b.y0
  const bh = (h - leg) * 0.5
  b.box('plastic_black', [w, bh, d], [0, y0 + leg + bh / 2, 0])
  b.box('metal', [w * 0.92, 0.12 * h, d * 0.92], [0, y0 + leg + bh + 0.06 * h, 0])
  const ch = h - leg - bh - 0.12 * h
  b.cyl('plastic_color', Math.min(w, d) * 0.3, ch, [0, y0 + leg + bh + 0.12 * h + ch / 2, 0], { seg: 16 })
  for (const sx of [-1, 1]) for (const sz of [-1, 1]) b.box('metal', [0.5, leg + 0.2, Math.min(1.2, d * 0.2)], [sx * w * 0.5 * 0.9, y0 + leg / 2, sz * d * 0.5 * 0.7])
})

/** Trimmer potentiometer: blue block with a brass slotted screw and three pins. */
export const Potentiometer = defineModel((b) => {
  const { w, h, d } = b
  const leg = h * 0.2
  const y0 = b.y0
  const bh = h - leg
  b.box('plastic_color', [w, bh, d], [0, y0 + leg + bh / 2, 0], { hint: 'cyan' })
  const r = Math.min(w, d) * 0.28
  b.cyl('copper', r, bh * 0.12, [-w * 0.1, y0 + leg + bh + bh * 0.02, 0], { seg: 18 })
  b.box('chip', [r * 1.7, bh * 0.08, Math.max(r * 0.28, 0.3)], [-w * 0.1, y0 + leg + bh + bh * 0.08, 0], { ry: 0.5 })
  for (const i of [-1, 0, 1]) b.box('metal', [0.45, leg + 0.2, 0.45], [i * w * 0.32, y0 + leg / 2, 0])
})

/** Piezo buzzer: black can with sound hole, two leads. */
export const Buzzer = defineModel((b) => {
  const { w, h, d } = b
  const r = Math.min(w, d) / 2
  const leg = h * 0.22
  const y0 = b.y0
  const bh = h - leg
  b.cyl('plastic_black', r, bh, [0, y0 + leg + bh / 2, 0], { seg: 28 })
  b.cyl('chip', r * 0.22, 0.2, [0, y0 + h + 0.02, 0], { seg: 12 })
  b.cyl('plastic_white', r * 0.55, 0.1, [0, y0 + h - 0.05, 0], { seg: 20 })
  for (const s of [-1, 1]) b.cyl('metal', Math.max(r * 0.05, 0.2), leg + 0.2, [s * r * 0.5, y0 + leg / 2, 0], { seg: 6 })
})
