// Part model registry: every PartModel key maps to a component; unknown keys fall back by shape.
import type { FC } from 'react'
import type { PartModel, ScenePart } from '../../types'
import type { ModelProps } from './kit'
import { ArduinoNano, ArduinoUno, BreadboardHalf, BuckConverter, Esp32Devkit, GenericMcuBoard, Perfboard, PiPico, RelayModule, SensorModule, SoilSensorCapacitive } from './boards'
import { DisplayEink, DisplayLcd1602, DisplayOled } from './displays'
import { Buzzer, CapacitorElectrolytic, Diode, Led5mm, MosfetTo220, Potentiometer, PushButton, Resistor } from './discrete'
import { DcMotor, PumpSubmersible, ServoSg90 } from './motion'
import { Battery18650, BatteryHolder, LipoPouch, UsbCPsu } from './power'
import { JstConnector, TerminalBlock, Tubing, WireBundle } from './connectors'
import { PlantPot, WaterTank } from './context'
import { GenericBoard, GenericBox, GenericCylinder } from './generic'
import { MATERIAL_MODELS } from './materials'

export { MATERIAL_MODELS }

export type { ModelProps } from './kit'

export const MODEL_COMPONENTS: Record<PartModel, FC<ModelProps>> = {
  esp32_devkit: Esp32Devkit,
  arduino_uno: ArduinoUno,
  arduino_nano: ArduinoNano,
  pi_pico: PiPico,
  generic_mcu_board: GenericMcuBoard,
  breadboard_half: BreadboardHalf,
  perfboard: Perfboard,
  relay_module: RelayModule,
  buck_converter: BuckConverter,
  sensor_module: SensorModule,
  soil_sensor_capacitive: SoilSensorCapacitive,
  display_oled: DisplayOled,
  display_eink: DisplayEink,
  display_lcd1602: DisplayLcd1602,
  mosfet_to220: MosfetTo220,
  resistor: Resistor,
  diode: Diode,
  capacitor_electrolytic: CapacitorElectrolytic,
  led_5mm: Led5mm,
  push_button: PushButton,
  potentiometer: Potentiometer,
  buzzer: Buzzer,
  pump_submersible: PumpSubmersible,
  dc_motor: DcMotor,
  servo_sg90: ServoSg90,
  usb_c_psu: UsbCPsu,
  battery_18650: Battery18650,
  battery_holder: BatteryHolder,
  lipo_pouch: LipoPouch,
  terminal_block: TerminalBlock,
  jst_connector: JstConnector,
  wire_bundle: WireBundle,
  tubing: Tubing,
  plant_pot: PlantPot,
  water_tank: WaterTank,
  generic_box: GenericBox,
  generic_cylinder: GenericCylinder,
  generic_board: GenericBoard,
}

const BY_SHAPE: Record<ScenePart['shape'], PartModel> = { box: 'generic_box', cylinder: 'generic_cylinder', board: 'generic_board' }

/** Component for a library key; unknown or missing keys fall back by the part's shape. */
export function modelFor(key: string | null | undefined, shape: ScenePart['shape']): FC<ModelProps> {
  const hit = key ? ((MODEL_COMPONENTS as Record<string, FC<ModelProps> | undefined>)[key] ?? MATERIAL_MODELS[key]) : undefined
  return hit ?? MODEL_COMPONENTS[BY_SHAPE[shape] ?? 'generic_box']
}

const CATCH_ALL = new Set(['generic_box', 'generic_cylinder', 'generic_board'])
// first match wins; whole words only (so 'keypad' / 'touchpad' stay electronics)
const LABEL_RULES: [string, string[]][] = [
  ['sheet_clear', ['window', 'acrylic', 'plexi', 'plexiglass', 'perspex', 'glass', 'lens', 'clear cover', 'transparent', 'polycarbonate', 'diffuser']],
  ['foam_pad', ['foam', 'gasket', 'cushion', 'sponge', 'felt', 'padding', 'pad']],
  ['tape_roll', ['tape', 'kapton', 'adhesive roll']],
  ['screw_set', ['screw', 'bolt', 'nut', 'fastener', 'standoff', 'insert', 'rivet']],
  ['plain_panel', ['label', 'sticker', 'paper', 'cardboard', 'spacer', 'shim', 'bracket', 'plate', 'magnet', 'sheet', 'panel', 'cover']],
]
const LABEL_RE: [string, RegExp][] = LABEL_RULES.map(([k, ws]) => [k, new RegExp(String.raw`\b(?:` + ws.join('|') + String.raw`)(?:s|es)?\b`, 'i')])

/** Catch-all (or missing) model keys are upgraded to a material stand-in when the label names one; specific keys are kept. */
export function refineModelKey(key: string | null | undefined, _shape: ScenePart['shape'], label: string): string | null | undefined {
  if (key && !CATCH_ALL.has(key)) return key
  for (const [k, re] of LABEL_RE) if (re.test(label ?? '')) return k
  return key
}
