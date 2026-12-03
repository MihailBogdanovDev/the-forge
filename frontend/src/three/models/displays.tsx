import type { Vec3 } from '../../types'
import { clamp, defineModel, maleHeader, pcb, smd } from './kit'

/** 0.96 inch OLED module: dark PCB, black glass panel, 4-pin header on the top edge. */
export const DisplayOled = defineModel(
  (b) => {
    const { w, d } = b
    const top = pcb(b, 'pcb_black', 1.2)
    const rem = b.y0 + b.h - top
    maleHeader(b, 0, -d / 2 + 1.5, clamp(Math.floor(w / 3 / 2.54), 2, 4), top, rem * 0.35, rem * 0.45)
    b.box('plastic_black', [w * 0.9, rem * 0.5, d * 0.62], [0, top + rem * 0.25, d * 0.08])
    b.box('screen', [w * 0.82, rem * 0.1, d * 0.5], [0, top + rem * 0.5 + 0.05, d * 0.08])
    smd(b, 'copper', 0, d / 2 - 2.2, top, [w * 0.55, 0.15, 1.8])
    smd(b, 'chip', w * 0.32, d / 2 - 2.5, top, [2.4, 0.5, 1.6])
  },
  { orient: 'x' },
)

/** E-paper panel: white glass slab, pale active area, amber flex ribbon and a small driver board. */
export const DisplayEink = defineModel(
  (b) => {
    const { w, d } = b
    const top = pcb(b, 'plastic_white', Math.max(b.h * 0.7, 0.5))
    const rem = b.y0 + b.h - top
    b.box('ceramic', [w * 0.9, rem * 0.5, d * 0.82], [w * 0.01, top + rem * 0.25, 0])
    b.box('plastic_color', [w * 0.3, 0.2, d * 0.3], [w * 0.48 - w * 0.05, top + rem * 0.2, d * 0.16], { hint: 'amber' })
    smd(b, 'pcb_black', -w * 0.42, 0, top, [w * 0.12, 0.5, d * 0.5])
    smd(b, 'chip', -w * 0.42, 0, top + 0.5, [w * 0.05, 0.4, w * 0.05])
  },
  { orient: 'x' },
)

/** 1602 character LCD: green PCB, metal bezel, backlit panel with 2x16 character cells, 16-pin header. */
export const DisplayLcd1602 = defineModel(
  (b) => {
    const { w, d } = b
    const top = pcb(b, 'pcb', 1.6)
    const rem = b.y0 + b.h - top
    maleHeader(b, 0, -d / 2 + 1.6, clamp(Math.floor((w * 0.7) / 2.54), 4, 16), top, rem * 0.25, rem * 0.1)
    const bw = w * 0.92
    const bd = d * 0.72
    const bz = d * 0.08
    const bh = rem * 0.78
    // bezel as four walls around the glass
    const wall = clamp(d * 0.07, 1, 3)
    b.box('metal', [bw, bh, wall], [0, top + bh / 2, bz - bd / 2 + wall / 2])
    b.box('metal', [bw, bh, wall], [0, top + bh / 2, bz + bd / 2 - wall / 2])
    b.box('metal', [wall, bh, bd], [-bw / 2 + wall / 2, top + bh / 2, bz])
    b.box('metal', [wall, bh, bd], [bw / 2 - wall / 2, top + bh / 2, bz])
    b.box('screen', [bw - 2 * wall, bh * 0.8, bd - 2 * wall], [0, top + bh * 0.4, bz])
    // character cells
    const sc = w / 80
    const cells: Vec3[] = []
    for (let r = 0; r < 2; r++) for (let c = 0; c < 16; c++) cells.push([(c - 7.5) * 3.55 * sc, top + bh * 0.8 + 0.03, bz + (r - 0.5) * 6.1 * Math.min(sc, d / 36)])
    b.instBox('chip', [2.95 * sc, 0.06, 5.5 * Math.min(sc, d / 36)], cells)
    if (!b.detail) b.box('metal', [bw - 2 * wall, 0.2, 2], [0, top + bh * 0.8 + 0.1, bz])
    smd(b, 'chip', w * 0.38, d / 2 - 3, top, [4, 0.8, 4])
  },
  { orient: 'x' },
)
