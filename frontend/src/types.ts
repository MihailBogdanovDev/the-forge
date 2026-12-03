// Mirrors backend/forge/models.py (spec §5.2). snake_case on purpose: this is the API shape.

export type StageName =
  | 'intake'
  | 'research'
  | 'design'
  | 'source_parts'
  | 'learn'
  | 'scene'
  | 'models'
  | 'cad'
  | 'assess'
  | 'guide'

export const STAGES: StageName[] = [
  'intake',
  'research',
  'design',
  'source_parts',
  'learn',
  'scene',
  'models',
  'cad',
  'assess',
  'guide',
]

export const STAGE_LABELS: Record<StageName, string> = {
  intake: 'brief',
  research: 'research',
  design: 'design',
  source_parts: 'parts',
  learn: 'learn',
  scene: 'scene',
  models: '3D models',
  cad: 'enclosure',
  assess: 'assess',
  guide: 'guide',
}

export type StageState = 'pending' | 'running' | 'done' | 'error' | 'skipped'

export interface Usage {
  input_tokens: number
  output_tokens: number
  thinking_tokens: number
  web_searches: number
  cost_usd: number
}

export interface StageStatus {
  state: StageState
  message: string
  started_at: string | null
  finished_at: string | null
  usage?: Usage | null
  attempt?: number
}

export type LogLevel = 'info' | 'warn' | 'error' | 'debug'
export interface LogEntry {
  seq: number
  ts: string
  stage: string | null
  level: LogLevel
  msg: string
  data: Record<string, unknown>
}

export type RenderMode = 'holo' | 'real'

export type SkillLevel = 'beginner' | 'intermediate' | 'advanced'

export interface Brief {
  title: string
  goal: string
  requirements: string[]
  constraints: string[]
  assumptions: string[]
  skill_level: SkillLevel
  owned_parts_used: string[]
}

export interface PriorArtItem {
  title: string
  url: string
  kind: 'product' | 'project' | 'video' | 'article'
  summary: string
  takeaways: string[]
}
export interface PriorArt {
  items: PriorArtItem[]
}

export type ComponentCategory =
  | 'microcontroller'
  | 'sensor'
  | 'actuator'
  | 'power'
  | 'passive'
  | 'module'
  | 'mechanical'
  | 'display'
  | 'connector'

export interface DesignComponent {
  id: string
  name: string
  role: string
  category: ComponentCategory
  key_specs: Record<string, string>
  qty: number
  owned: boolean
  size_mm: [number, number, number]
}

export type Signal =
  | 'power'
  | 'ground'
  | 'data'
  | 'analog'
  | 'pwm'
  | 'i2c'
  | 'spi'
  | 'uart'
  | 'other'

export interface Connection {
  from_component: string
  from_pin: string
  to_component: string
  to_pin: string
  signal: Signal
  note: string
}

export interface Design {
  summary: string
  components: DesignComponent[]
  connections: Connection[]
  power_notes: string
  firmware_outline: string[]
  safety_notes: string[]
}

export interface Alternative {
  vendor: string
  url: string | null
  unit_price: number | null
}

export interface BomItem {
  component_id: string
  name: string
  qty: number
  unit_price: number | null
  currency: string
  vendor: string
  url: string | null
  alternatives: Alternative[]
  owned: boolean
  notes: string
}

export interface Bom {
  currency: string
  items: BomItem[]
  total_estimate: number | null
  total_excluding_owned: number | null
  priced_on: string | null
  disclaimer: string
}

export interface LearningResource {
  title: string
  url: string
  kind: 'video' | 'article' | 'docs'
  minutes?: number | null
}
export interface LearningTopic {
  topic: string
  why_it_matters: string
  resources: LearningResource[]
}
export interface Learning {
  topics: LearningTopic[]
}

export type ColorHint = 'cyan' | 'amber' | 'green' | 'red' | 'violet'
export type Vec3 = [number, number, number]

export interface ScenePin {
  name: string
  offset_mm: Vec3
}
export type MaterialRole =
  | 'pcb'
  | 'pcb_blue'
  | 'pcb_black'
  | 'metal'
  | 'copper'
  | 'chip'
  | 'plastic_black'
  | 'plastic_white'
  | 'plastic_color'
  | 'rubber'
  | 'glass'
  | 'screen'
  | 'water'
  | 'soil'
  | 'ceramic'

export const PART_MODELS = [
  // boards
  'esp32_devkit', 'arduino_uno', 'arduino_nano', 'pi_pico', 'generic_mcu_board', 'breadboard_half', 'perfboard',
  'relay_module', 'buck_converter', 'sensor_module', 'soil_sensor_capacitive',
  // displays
  'display_oled', 'display_eink', 'display_lcd1602',
  // discrete
  'mosfet_to220', 'resistor', 'diode', 'capacitor_electrolytic', 'led_5mm', 'push_button', 'potentiometer', 'buzzer',
  // motion
  'pump_submersible', 'dc_motor', 'servo_sg90',
  // power
  'usb_c_psu', 'battery_18650', 'battery_holder', 'lipo_pouch',
  // connectors
  'terminal_block', 'jst_connector', 'wire_bundle', 'tubing',
  // context
  'plant_pot', 'water_tank',
  // fallbacks
  'generic_box', 'generic_cylinder', 'generic_board',
] as const
export type PartModel = (typeof PART_MODELS)[number]

export type Mount = 'enclosure' | 'lid' | 'external'

export interface CadHint {
  mpn?: string | null
  catalog_key?: string | null
  kicad?: string | null
}

export interface Asset {
  tier: 'user' | 'vendor' | 'kicad' | 'library' | 'procedural'
  key: string
  glb_url?: string | null
  source_url?: string | null
  license?: string | null
  attribution?: string | null
  bbox_mm?: number[] | null
  note?: string
}

export interface SceneAssets {
  parts: Record<string, Asset>
}

export interface ScenePart {
  id: string
  label: string
  shape: 'box' | 'cylinder' | 'board'
  size_mm: Vec3
  /** bench (exploded) layout */
  position_mm: Vec3
  rotation_deg: Vec3
  color_hint: ColorHint
  pins: ScenePin[]
  // --- Scene v2 (all optional: v1 projects omit them) ---
  model?: PartModel
  assembled_position_mm?: Vec3 | null
  assembled_rotation_deg?: Vec3 | null
  mount?: Mount
  explode_order?: number
  is_context?: boolean
  cad?: CadHint | null
}

export interface Standoff {
  position_mm: [number, number]
  height_mm: number
  hole_d_mm: number
}
export type CutoutFace = '+x' | '-x' | '+z' | '-z' | '+y' | '-y'
export interface Cutout {
  name: string
  face: CutoutFace
  center_mm: [number, number]
  size_mm: [number, number]
  shape: 'rect' | 'circle'
}
export interface EnclosureSpec {
  center_mm: Vec3
  outer_mm: Vec3
  wall_mm: number
  lid_height_mm: number
  standoffs: Standoff[]
  cutouts: Cutout[]
}
export interface SceneWire {
  from_part: string
  from_pin: string
  to_part: string
  to_pin: string
  signal: Signal
}
export interface Scene {
  parts: ScenePart[]
  wires: SceneWire[]
  enclosure?: EnclosureSpec | null
}

export interface PrintSettings {
  material: string
  layer_height_mm: number
  infill_pct: number
  supports: boolean
}
export interface Cad {
  part_name: string
  description: string
  script: string
  stl_url: string | null
  glb_url: string | null
  lid_stl_url?: string | null
  lid_glb_url?: string | null
  fallback?: boolean
  error: string | null
  print_settings: PrintSettings
}

export type Severity = 'low' | 'medium' | 'high'
export interface Risk {
  risk: string
  severity: Severity
  mitigation: string
}
export interface Tool {
  name: string
  why: string
  est_price?: number | null
}
export interface Assessment {
  feasibility_score: number
  difficulty: 'easy' | 'moderate' | 'hard' | 'expert'
  estimated_hours: number
  estimated_cost: number
  risks: Risk[]
  skill_gaps: string[]
  hazards: string[]
  tools_required: Tool[]
  tools_optional: Tool[]
  verdict: string
}

export interface GuideStep {
  n: number
  title: string
  summary: string
  details: string[]
  parts_used: string[]
  tools_used: string[]
  warnings: string[]
  checkpoint: string
  minutes: number
  assembly_parts?: string[]
}
export interface Guide {
  steps: GuideStep[]
}

export interface Project {
  id: string
  title: string
  prompt: string
  created_at: string
  status: 'running' | 'done' | 'error'
  stages: Partial<Record<StageName, StageStatus>>
  mock: boolean
  usage?: Usage | null
  brief?: Brief | null
  prior_art?: PriorArt | null
  design?: Design | null
  bom?: Bom | null
  learning?: Learning | null
  scene?: Scene | null
  models?: SceneAssets | null
  cad?: Cad | null
  assessment?: Assessment | null
  guide?: Guide | null
}

export interface ProjectSummary {
  id: string
  title: string
  status: Project['status']
  created_at: string
}

export interface InventoryItem {
  name: string
  qty: number
  notes: string
}
export interface Inventory {
  items: InventoryItem[]
}

export interface Health {
  mock: boolean
  cad_available: boolean
}

/** SSE `stage` event payload */
export interface StageEvent extends StageStatus {
  type?: 'stage'
  stage: StageName
}

/** One row of GET /api/partlib/catalog (the model gallery). */
export interface CatalogEntry {
  key: string
  tier: 'vendor' | 'library' | 'kicad' | 'user'
  title: string
  glb_url: string | null
  bbox_mm: number[] | null
  size_mm: number[]
  license: string
  attribution: string
}
