import type { Vec3 } from '../../types'
import { clamp, defineModel, dip, elecCap, femaleHeader, maleHeader, pcb, row, smd, tactile, usbMicro } from './kit'

/** ESP32 DevKit: black PCB, metal RF can + copper antenna meander at +X, micro-USB and two buttons at -X, two header rows. */
export const Esp32Devkit = defineModel(
  (b) => {
    const { w, d } = b
    const top = pcb(b, 'pcb_black', 1.6)
    const rem = b.y0 + b.h - top
    const hz = d / 2 - clamp(d * 0.06, 1, 1.8)
    const n = clamp(Math.floor((w * 0.72) / 2.54), 4, 19)
    for (const z of [-hz, hz]) maleHeader(b, -w * 0.07, z, n, top, rem * 0.35, rem * 0.65)
    // RF module: shield can, label, antenna meander
    const canW = w * 0.3
    const canD = clamp(d * 0.58, 4, d - 2 * clamp(d * 0.06, 1, 1.8) - 3)
    b.box('metal', [canW, rem * 0.5, canD], [w * 0.13, top + rem * 0.25, 0])
    b.box('plastic_black', [canW * 0.7, 0.06, canD * 0.6], [w * 0.13, top + rem * 0.5 + 0.03, 0], { })
    const ax0 = w * 0.3
    const ax1 = w * 0.47
    const bars = 5
    const bz = canD * 0.9
    for (let i = 0; i < bars; i++) {
      const x = ax0 + ((ax1 - ax0) * i) / (bars - 1)
      b.box('copper', [Math.min(0.6, (ax1 - ax0) / (bars * 2)), 0.1, bz], [x, top + 0.05, 0])
      if (i < bars - 1) b.box('copper', [(ax1 - ax0) / (bars - 1), 0.1, 0.6], [x + (ax1 - ax0) / (bars - 1) / 2, top + 0.05, (i % 2 ? -1 : 1) * (bz / 2 - 0.3)])
    }
    // USB + buttons + bridge chip
    usbMicro(b, -w / 2, 0, top, clamp(rem * 0.5, 1, 3), -1, clamp(d * 0.27, 3, 7.6))
    for (const z of [-1, 1]) tactile(b, -w * 0.3, z * d * 0.27, top, clamp(d * 0.13, 2, 3.8), clamp(rem * 0.3, 0.8, 1.8))
    smd(b, 'chip', -w * 0.2, 0, top, [clamp(w * 0.09, 2, 5), rem * 0.12, clamp(w * 0.09, 2, 5)])
    smd(b, 'plastic_black', -w * 0.1, d * 0.05, top, [2.6, rem * 0.1, 1.6])
    smd(b, 'plastic_white', -w * 0.34, d * 0.1, top, [0.9, 0.3, 0.6])
  },
  { orient: 'x' },
)

/** Arduino Uno: blue PCB, metal USB-B, black barrel jack, DIP chip, female headers. */
export const ArduinoUno = defineModel(
  (b) => {
    const { w, d } = b
    const top = pcb(b, 'pcb_blue', 1.6)
    const rem = b.y0 + b.h - top
    const sc = Math.min(1, w / 68.6)
    const cnt = (n: number) => Math.max(2, Math.round(n * sc))
    const hh = rem * 0.62
    const zt = -d / 2 + 2.4
    const zb = d / 2 - 2.4
    // digital row (10 + 8) along the top edge, power (8) + analog (6) along the bottom
    const nA = cnt(10)
    const nB = cnt(8)
    const rx = w / 2 - 3
    femaleHeader(b, rx - (nB * 2.54) / 2, zt, nB, top, hh)
    femaleHeader(b, rx - nB * 2.54 - 1.5 - (nA * 2.54) / 2, zt, nA, top, hh)
    const nAn = cnt(6)
    const nPw = cnt(8)
    femaleHeader(b, rx - (nAn * 2.54) / 2, zb, nAn, top, hh)
    femaleHeader(b, rx - nAn * 2.54 - 1.5 - (nPw * 2.54) / 2, zb, nPw, top, hh)
    // USB-B (metal) and DC barrel jack (black), both overhanging the -X edge
    b.box('metal', [w * 0.2, rem * 0.82, d * 0.24], [-w / 2 + w * 0.1 - w * 0.03, top + rem * 0.41, -d * 0.24])
    b.box('plastic_black', [w * 0.19, rem * 0.78, d * 0.22], [-w / 2 + w * 0.095 - w * 0.02, top + rem * 0.39, d * 0.27])
    if (b.detail) b.cyl('metal', Math.min(d * 0.035, 1.5), 0.3, [-w / 2 - w * 0.012, top + rem * 0.4, d * 0.27], { axis: 'x' })
    // ATmega328P in its socket, USB bridge, crystal, reset button, caps
    dip(b, w * 0.12, d * 0.1, top, Math.min(35, w * 0.4), d * 0.14, rem * 0.28)
    b.box('chip', [w * 0.1, rem * 0.08, w * 0.1], [-w * 0.2, top + rem * 0.04, -d * 0.05])
    b.box('metal', [w * 0.11, rem * 0.2, d * 0.07], [-w * 0.2, top + rem * 0.1, d * 0.2])
    tactile(b, -w * 0.3, -d * 0.02, top, d * 0.1, clamp(rem * 0.25, 1, 3.4))
    elecCap(b, -w * 0.1, d * 0.28, top, Math.min(d * 0.06, 3.2), rem * 0.5)
    elecCap(b, -w * 0.18, d * 0.38, top, Math.min(d * 0.06, 3.2), rem * 0.5)
    maleHeader(b, w / 2 - 4.5, -d * 0.1, 3, top, rem * 0.2, rem * 0.1, 2.54, true)
    smd(b, 'plastic_white', w * 0.3, d * 0.28, top, [1.2, 0.3, 2])
  },
  { orient: 'x' },
)

/** Arduino Nano: small blue board, mini-USB at -X, big header rows both sides, TQFP chip. */
export const ArduinoNano = defineModel(
  (b) => {
    const { w, d } = b
    const top = pcb(b, 'pcb_blue', 1.6)
    const rem = b.y0 + b.h - top
    const n = clamp(Math.floor((w - 6) / 2.54), 4, 15)
    for (const z of [-1, 1]) maleHeader(b, w * 0.04, z * (d / 2 - 1.4), n, top, rem * 0.4, rem * 0.6)
    usbMicro(b, -w / 2, 0, top, clamp(rem * 0.5, 1, 3), -1, clamp(d * 0.4, 3, 7.7))
    const c = clamp(d * 0.3, 3, 7)
    b.box('chip', [c, rem * 0.1, c], [w * 0.1, top + rem * 0.05, 0])
    smd(b, 'chip', -w * 0.17, d * 0.05, top, [c * 0.7, rem * 0.1, c * 0.7])
    tactile(b, w * 0.3, 0, top, clamp(d * 0.2, 2, 3.8), clamp(rem * 0.3, 0.8, 1.8))
    smd(b, 'metal', -w * 0.02, -d * 0.18, top, [clamp(w * 0.08, 2, 4), rem * 0.15, 1.8])
    smd(b, 'plastic_white', w * 0.2, d * 0.2, top, [0.9, 0.3, 0.6])
  },
  { orient: 'x' },
)

/** Raspberry Pi Pico: green PCB, castellated pads along both edges, RP2040, micro-USB, BOOTSEL. */
export const PiPico = defineModel(
  (b) => {
    const { w, d } = b
    const top = pcb(b, 'pcb', Math.min(1.0, b.h * 0.4))
    const rem = b.y0 + b.h - top
    const n = clamp(Math.floor((w - 6) / 2.54), 4, 20)
    const x0 = -((n - 1) * 2.54) / 2 + w * 0.02
    for (const z of [-1, 1]) b.instBox('copper', [1.6, 0.1, 1.8], row(x0, n, 2.54, top + 0.05, z * (d / 2 - 1.1)))
    usbMicro(b, -w / 2, 0, top, clamp(rem * 0.7, 1, 2.8), -1, clamp(d * 0.36, 3, 7.5))
    const c = clamp(d * 0.33, 3, 7)
    b.box('chip', [c, rem * 0.5, c], [w * 0.08, top + rem * 0.25, 0])
    smd(b, 'chip', w * 0.27, d * 0.12, top, [w * 0.1, rem * 0.3, d * 0.2])
    b.box('plastic_white', [clamp(d * 0.2, 2, 4), rem * 0.45, clamp(d * 0.2, 2, 4)], [-w * 0.3, top + rem * 0.22, 0])
    smd(b, 'metal', w * 0.38, -d * 0.1, top, [3, rem * 0.2, 2])
  },
  { orient: 'x' },
)

export const GenericMcuBoard = defineModel(
  (b) => {
    const { w, d } = b
    const top = pcb(b, 'pcb', 1.6)
    const rem = b.y0 + b.h - top
    const n = clamp(Math.floor((w - 8) / 2.54), 3, 20)
    for (const z of [-1, 1]) maleHeader(b, 0, z * (d / 2 - 1.5), n, top, rem * 0.35, rem * 0.65)
    const c = clamp(Math.min(w, d) * 0.3, 3, 10)
    b.box('chip', [c, rem * 0.2, c], [w * 0.1, top + rem * 0.1, 0])
    usbMicro(b, -w / 2, 0, top, clamp(rem * 0.5, 1, 3), -1, clamp(d * 0.3, 3, 7.6))
    smd(b, 'metal', -w * 0.2, d * 0.15, top, [3, rem * 0.2, 2])
    smd(b, 'plastic_black', w * 0.3, -d * 0.12, top, [3, rem * 0.15, 2])
  },
  { orient: 'x' },
)

/** Half breadboard: white body, instanced hole grid, red / blue rail stripes, centre channel. */
export const BreadboardHalf = defineModel(
  (b) => {
    const { w, d } = b
    b.box('plastic_white', [w, b.h, d], [0, 0, 0])
    const top = b.y0 + b.h
    const cols = clamp(Math.floor((w - 8) / 2.54), 4, 30)
    const x0 = -((cols - 1) * 2.54) / 2
    const rowsPer = clamp(Math.floor((d / 2 - 9) / 2.54), 1, 5)
    const holes: Vec3[] = []
    for (let c = 0; c < cols; c++) {
      for (let r = 0; r < rowsPer; r++) for (const s of [-1, 1]) holes.push([x0 + c * 2.54, top + 0.02, s * (3.81 + 1.27 + r * 2.54)])
    }
    // rails: two lines per side, holes in groups of five
    const railN = clamp(Math.floor((w - 12) / 2.54), 5, 25)
    const rx0 = -((railN - 1) * 2.54) / 2
    const lines = [d / 2 - 2.2, d / 2 - 4.7]
    for (const l of lines) {
      for (const s of [-1, 1]) {
        for (let i = 0; i < railN; i++) if ((i + 1) % 6 !== 0) holes.push([rx0 + i * 2.54 + Math.floor(i / 5) * 1.27 - 0.6, top + 0.02, s * l])
      }
    }
    b.instBox('plastic_black', [1.4, 0.14, 1.4], holes)
    for (const s of [-1, 1]) {
      b.box('plastic_color', [w * 0.86, 0.14, 0.45], [0, top + 0.03, s * (d / 2 - 1.1)], { hint: 'red' })
      b.box('plastic_color', [w * 0.86, 0.14, 0.45], [0, top + 0.03, s * (d / 2 - 6)], { hint: 'cyan' })
    }
    b.box('rubber', [w * 0.94, 0.12, 2.2], [0, top + 0.02, 0])
    if (!b.detail) {
      b.box('plastic_white', [w * 0.9, 0.2, 1], [0, top + 0.1, 0])
    }
  },
  { orient: 'x' },
)

export const Perfboard = defineModel(
  (b) => {
    const { w, d } = b
    const top = pcb(b, 'pcb', 1.6, w, d)
    const cols = clamp(Math.floor(w / 2.54) - 1, 2, 40)
    const rows = clamp(Math.floor(d / 2.54) - 1, 2, 30)
    const pads: Vec3[] = []
    const x0 = -((cols - 1) * 2.54) / 2
    const z0 = -((rows - 1) * 2.54) / 2
    for (let i = 0; i < cols; i++) for (let j = 0; j < rows; j++) pads.push([x0 + i * 2.54, top + 0.04, z0 + j * 2.54])
    b.instBox('copper', [1.9, 0.08, 1.9], pads)
    if (!b.detail) b.box('pcb', [w * 0.9, 0.2, d * 0.9], [0, top + 0.1, 0])
  },
  { orient: 'x' },
)

/** 1-channel relay module: blue PCB, blue relay cube, green screw terminal, 3-pin signal header, LED. */
export const RelayModule = defineModel(
  (b) => {
    const { w, d } = b
    const top = pcb(b, 'pcb_blue', 1.6)
    const rem = b.y0 + b.h - top
    b.box('plastic_color', [w * 0.36, rem * 0.78, d * 0.82], [-w * 0.02, top + rem * 0.39, 0], { hint: 'cyan' })
    b.box('plastic_white', [w * 0.24, 0.08, d * 0.5], [-w * 0.02, top + rem * 0.78 + 0.04, 0])
    // screw terminal (+X)
    const n = 3
    const th = rem * 0.6
    b.box('plastic_color', [w * 0.2, th, d * 0.86], [w * 0.38, top + th / 2, 0], { hint: 'green' })
    for (let i = 0; i < n; i++) {
      const z = ((i - 1) * d * 0.86) / 3
      b.cyl('metal', Math.min(d * 0.08, 2), 0.4, [w * 0.38, top + th + 0.15, z], { seg: 10 })
      smd(b, 'chip', w * 0.38 + w * 0.08, z, top + th * 0.2, [0.2, th * 0.3, d * 0.12])
    }
    maleHeader(b, -w * 0.42, 0, 3, top, rem * 0.3, rem * 0.5, 2.54, true)
    smd(b, 'chip', -w * 0.28, d * 0.3, top, [3, rem * 0.15, 2])
    smd(b, 'plastic_color', -w * 0.28, -d * 0.3, top, [1.2, 0.5, 0.8], { hint: 'red' })
    smd(b, 'plastic_black', w * 0.2, d * 0.3, top, [3, rem * 0.14, 1.6])
  },
  { orient: 'x' },
)

/** LM2596-style buck converter: blue PCB, black inductor, two electrolytic caps, blue trimmer, corner pads. */
export const BuckConverter = defineModel(
  (b) => {
    const { w, d } = b
    const top = pcb(b, 'pcb_blue', 1.4)
    const rem = b.y0 + b.h - top
    b.box('plastic_black', [w * 0.3, rem * 0.55, d * 0.42], [-w * 0.08, top + rem * 0.275, -d * 0.08])
    b.box('copper', [w * 0.24, 0.1, 0.5], [-w * 0.08, top + rem * 0.55 + 0.05, -d * 0.08])
    const r = clamp(Math.min(w * 0.14, d * 0.2), 1.5, 4)
    elecCap(b, w * 0.32, -d * 0.2, top, r, rem * 0.7)
    elecCap(b, w * 0.32, d * 0.2, top, r, rem * 0.7)
    b.box('plastic_color', [w * 0.14, rem * 0.35, w * 0.14], [-w * 0.34, top + rem * 0.175, d * 0.25], { hint: 'cyan' })
    b.cyl('metal', w * 0.04, 0.2, [-w * 0.34, top + rem * 0.35 + 0.1, d * 0.25], { seg: 8 })
    smd(b, 'chip', -w * 0.08, d * 0.3, top, [w * 0.18, rem * 0.15, d * 0.18])
    smd(b, 'plastic_black', w * 0.1, -d * 0.36, top, [w * 0.1, rem * 0.15, 1.6])
    const c = [[-1, -1], [1, -1], [-1, 1], [1, 1]] as const
    b.instBox('copper', [2.2, 0.12, 2.2], c.map(([sx, sz]) => [sx * (w / 2 - 1.8), top + 0.06, sz * (d / 2 - 1.8)] as Vec3))
    if (!b.detail) for (const [sx, sz] of c) b.box('copper', [2.2, 0.3, 2.2], [sx * (w / 2 - 1.8), top + 0.15, sz * (d / 2 - 1.8)])
  },
  { orient: 'x' },
)

/** Generic breakout: blue PCB, chip, 4-pin header on one edge, trimmer and LED. */
export const SensorModule = defineModel(
  (b) => {
    const { w, d } = b
    const top = pcb(b, 'pcb_blue', 1.4)
    const rem = b.y0 + b.h - top
    maleHeader(b, -w / 2 + 2, 0, clamp(Math.floor((d - 3) / 2.54), 3, 6), top, rem * 0.35, rem * 0.5, 2.54, true)
    const c = clamp(Math.min(w, d) * 0.3, 2.5, 6)
    b.box('chip', [c, rem * 0.18, c * 0.8], [w * 0.05, top + rem * 0.09, 0])
    b.box('plastic_color', [clamp(w * 0.2, 3, 8), rem * 0.45, clamp(d * 0.3, 3, 7)], [w * 0.3, top + rem * 0.225, 0], { hint: 'cyan' })
    smd(b, 'plastic_color', -w * 0.15, d * 0.3, top, [1.4, 0.5, 0.9], { hint: 'red' })
    smd(b, 'plastic_color', -w * 0.15, -d * 0.3, top, [1.4, 0.5, 0.9], { hint: 'green' })
  },
  { orient: 'x' },
)

/** Capacitive soil moisture probe: long dark PCB with rounded tip, exposed copper probe, JST connector, 555 chip. */
export const SoilSensorCapacitive = defineModel(
  (b) => {
    const { w, d } = b
    const t = Math.min(1.6, b.h * 0.45)
    const top = b.y0 + t
    const rem = b.y0 + b.h - top
    b.box('pcb_black', [w, t, d - w / 2], [0, b.y0 + t / 2, w / 4])
    b.cyl('pcb_black', w / 2, t, [0, b.y0 + t / 2, -d / 2 + w / 2], { seg: 24 })
    // probe traces (copper) along the lower two thirds
    const pl = d * 0.55
    const pz = -d / 2 + w * 0.8 + pl / 2
    for (const s of [-1, 1]) b.box('copper', [w * 0.14, 0.1, pl], [s * w * 0.28, top + 0.05, pz])
    b.box('copper', [w * 0.42, 0.1, pl * 0.96], [0, top + 0.05, pz])
    b.box('plastic_white', [w * 0.9, 0.1, 0.8], [0, top + 0.1, -d / 2 + w * 0.8 + pl + 1.2])
    // electronics at the +Z end
    b.box('plastic_white', [w * 0.6, rem * 0.9, 6], [0, top + rem * 0.45, d / 2 - 4])
    smd(b, 'chip', -w * 0.2, d / 2 - 12, top, [4.4, rem * 0.2, 3.6])
    smd(b, 'plastic_black', w * 0.2, d / 2 - 12, top, [2.2, rem * 0.15, 1.8])
    smd(b, 'chip', w * 0.05, d / 2 - 16, top, [1.6, 0.5, 0.9])
  },
  { orient: 'z' },
)
