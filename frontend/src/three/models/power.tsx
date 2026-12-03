import type { Builder } from './kit'
import { clamp, defineModel, elecCap, pcb, smd, usbC } from './kit'

/** 5 V USB-C supply board: PCB with USB-C receptacle at -X, inductor, cap, chip and output pads at +X. */
export const UsbCPsu = defineModel(
  (b) => {
    const { w, d } = b
    const top = pcb(b, 'pcb', 1.4)
    const rem = b.y0 + b.h - top
    usbC(b, -w / 2, 0, top, rem * 0.9, -1, clamp(d * 0.4, 5, 9))
    b.box('plastic_black', [w * 0.2, rem * 0.5, w * 0.2], [w * 0.0, top + rem * 0.25, -d * 0.12])
    elecCap(b, w * 0.18, d * 0.2, top, clamp(Math.min(w, d) * 0.12, 1.5, 3.5), rem * 0.8)
    smd(b, 'chip', -w * 0.12, d * 0.25, top, [4, rem * 0.2, 3.2])
    b.instBox('copper', [3.2, 0.12, 3.2], [[w / 2 - 3, top + 0.06, -d * 0.2], [w / 2 - 3, top + 0.06, d * 0.2]])
    if (!b.detail) for (const z of [-1, 1]) b.box('copper', [3, 0.3, 3], [w / 2 - 3, top + 0.15, z * d * 0.2])
    smd(b, 'plastic_color', w * 0.3, -d * 0.3, top, [1.2, 0.5, 0.8])
  },
  { orient: 'x' },
)

/** One 18650 cell lying along X. */
function cell(b: Builder, cx: number, cy: number, cz: number, len: number, r: number) {
  const nub = Math.min(len * 0.025, 1.2)
  b.cyl('plastic_color', r, len - nub, [cx - nub / 2, cy, cz], { axis: 'x', seg: 28, hint: 'cyan' })
  b.cyl('metal', r * 0.98, len * 0.012, [cx - len / 2 + len * 0.006, cy, cz], { axis: 'x', seg: 28 })
  b.cyl('metal', r * 0.98, len * 0.015, [cx + len / 2 - nub - len * 0.0075, cy, cz], { axis: 'x', seg: 28 })
  b.cyl('metal', r * 0.38, nub, [cx + len / 2 - nub / 2, cy, cz], { axis: 'x', seg: 14 })
  b.cyl('plastic_white', r * 1.01, len * 0.03, [cx + len * 0.4, cy, cz], { axis: 'x', seg: 28 })
}

export const Battery18650 = defineModel(
  (b) => {
    cell(b, 0, 0, 0, b.w, Math.min(b.h, b.d) / 2)
  },
  { orient: 'x' },
)

/** Single 18650 holder: black tray with a cell, spring contacts and red/black leads. */
export const BatteryHolder = defineModel(
  (b) => {
    const { w, h, d } = b
    const y0 = b.y0
    const lead = w * 0.12
    const hw = w - lead
    const cx = lead / 2
    const wall = clamp(d * 0.07, 0.8, 2)
    const trayH = h * 0.55
    b.box('plastic_black', [hw, wall, d], [cx, y0 + wall / 2, 0])
    for (const s of [-1, 1]) b.box('plastic_black', [hw, trayH, wall], [cx, y0 + trayH / 2, s * (d / 2 - wall / 2)])
    for (const s of [-1, 1]) b.box('plastic_black', [wall * 1.5, h * 0.8, d], [cx + s * (hw / 2 - wall * 0.75), y0 + h * 0.4, 0])
    const r = Math.min((d - 2 * wall) / 2, (h - wall) / 2) * 0.96
    cell(b, cx, y0 + wall + r, 0, hw - wall * 4, r)
    b.box('metal', [wall * 0.6, h * 0.4, d * 0.4], [cx - hw / 2 + wall * 1.6, y0 + h * 0.4, 0])
    b.box('metal', [wall * 0.6, h * 0.4, d * 0.4], [cx + hw / 2 - wall * 1.6, y0 + h * 0.4, 0])
    const wr = clamp(d * 0.04, 0.3, 0.9)
    b.cyl('plastic_color', wr, lead + 0.4, [-w / 2 + lead / 2, y0 + h * 0.3, -d * 0.15], { axis: 'x', seg: 6, hint: 'red' })
    b.cyl('plastic_black', wr, lead + 0.4, [-w / 2 + lead / 2, y0 + h * 0.3, d * 0.15], { axis: 'x', seg: 6 })
  },
  { orient: 'x' },
)

/** LiPo pouch cell: wrapped flat pouch, foil seal edge, red/black wires with a white JST plug. */
export const LipoPouch = defineModel(
  (b) => {
    const { w, h, d } = b
    const y0 = b.y0
    const pw = w * 0.78
    const px = -w / 2 + pw / 2
    b.box('plastic_color', [pw, h, d], [px, 0, 0], { hint: 'cyan' })
    b.box('metal', [w * 0.04, h * 0.5, d * 0.92], [px + pw / 2 + w * 0.02, 0, 0])
    b.box('plastic_white', [pw * 0.5, 0.05, d * 0.5], [px - pw * 0.05, h / 2 + 0.02, 0])
    const wr = clamp(Math.min(h, d) * 0.06, 0.3, 0.9)
    const x1 = px + pw / 2 + w * 0.04
    const wl = w / 2 - x1 - w * 0.07
    b.cyl('plastic_color', wr, wl + 0.2, [x1 + wl / 2, y0 + h * 0.3, -d * 0.12], { axis: 'x', seg: 6, hint: 'red' })
    b.cyl('plastic_black', wr, wl + 0.2, [x1 + wl / 2, y0 + h * 0.3, d * 0.12], { axis: 'x', seg: 6 })
    b.box('plastic_white', [w * 0.07, clamp(h * 0.7, 2, 6), clamp(d * 0.3, 3, 6)], [w / 2 - w * 0.035, y0 + clamp(h * 0.7, 2, 6) / 2, 0])
  },
  { orient: 'x' },
)
