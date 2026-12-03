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
  const hit = key ? (MODEL_COMPONENTS as Record<string, FC<ModelProps> | undefined>)[key] : undefined
  return hit ?? MODEL_COMPONENTS[BY_SHAPE[shape] ?? 'generic_box']
}
