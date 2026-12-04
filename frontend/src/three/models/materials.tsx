// Non-electronic stand-ins (windows, foam, tape, screws, panels). Frontend-only: not part of the backend PartModel literal;
// picked from the part label by refineModelKey() in index.tsx.
import type { FC } from 'react'
import { defineModel } from './kit'
import type { ModelProps } from './kit'

export const SheetClear = defineModel((b) => {
  b.box('glass', [b.w, b.h, b.d], [0, 0, 0])
  b.box('glass', [b.w, Math.min(b.h * 1.2, b.h + 0.2), Math.min(0.6, b.d * 0.05)], [0, 0, b.d / 2 - 0.3])
})

export const FoamPad = defineModel((b) => {
  b.box('foam', [b.w, b.h * 0.85, b.d], [0, b.y0 + b.h * 0.425, 0])
  b.box('foam', [b.w * 0.92, b.h * 0.15, b.d * 0.92], [0, b.y0 + b.h * 0.925, 0])
})

export const TapeRoll = defineModel((b) => {
  const r = Math.min(b.w, b.d) / 2
  b.cyl('plastic_color', r, b.h, [0, 0, 0], { seg: 32 })
  b.cyl('plastic_white', r * 0.42, b.h * 1.02, [0, 0, 0], { seg: 24 })
})

export const ScrewSet = defineModel((b) => {
  const r = Math.max(Math.min(b.w, b.d) * 0.16, 0.3)
  const spots: [number, number][] = [[-b.w * 0.3, -b.d * 0.3], [b.w * 0.3, -b.d * 0.3], [0, b.d * 0.3]]
  for (const [x, z] of spots) {
    const head = b.h * 0.2
    b.cyl('metal', r * 0.55, b.h - head, [x, b.y0 + (b.h - head) / 2, z], { seg: 10 })
    b.cyl('metal', r, head, [x, b.y0 + b.h - head / 2, z], { seg: 12 })
  }
})

export const PlainPanel = defineModel((b) => {
  b.box('plastic_color', [b.w, b.h, b.d], [0, 0, 0])
})

export const MATERIAL_MODELS: Record<string, FC<ModelProps>> = {
  sheet_clear: SheetClear,
  foam_pad: FoamPad,
  tape_roll: TapeRoll,
  screw_set: ScrewSet,
  plain_panel: PlainPanel,
}
