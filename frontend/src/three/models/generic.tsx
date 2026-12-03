import { defineModel, maleHeader, pcb, smd, clamp } from './kit'

export const GenericBox = defineModel((b) => {
  b.box('plastic_color', [b.w, b.h, b.d], [0, 0, 0])
})

export const GenericCylinder = defineModel((b) => {
  b.cyl('plastic_black', Math.min(b.w, b.d) / 2, b.h, [0, 0, 0], { seg: 32 })
})

export const GenericBoard = defineModel(
  (b) => {
    const { w, d } = b
    const top = pcb(b, 'pcb', 1.6)
    const rem = b.y0 + b.h - top
    const n = clamp(Math.floor((w - 6) / 2.54), 2, 16)
    maleHeader(b, 0, d / 2 - 1.5, n, top, rem * 0.4, rem * 0.5)
    const c = clamp(Math.min(w, d) * 0.28, 3, 10)
    b.box('chip', [c, rem * 0.3, c], [-w * 0.1, top + rem * 0.15, -d * 0.1])
    smd(b, 'plastic_black', w * 0.25, -d * 0.2, top, [3, rem * 0.2, 2])
    smd(b, 'metal', -w * 0.35, d * 0.1, top, [3, rem * 0.2, 2])
  },
  { orient: 'x' },
)
