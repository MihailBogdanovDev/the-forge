// Mirrors backend/forge/models.py (spec §5.2). snake_case on purpose: this is the API shape.

export type StageName =
  | 'intake'
  | 'research'
  | 'design'
  | 'source_parts'
  | 'learn'
  | 'scene'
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
  cad: 'enclosure',
  assess: 'assess',
  guide: 'guide',
}

export type StageState = 'pending' | 'running' | 'done' | 'error' | 'skipped'

export interface StageStatus {
  state: StageState
  message: string
  started_at: string | null
  finished_at: string | null
}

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
export interface ScenePart {
  id: string
  label: string
  shape: 'box' | 'cylinder' | 'board'
  size_mm: Vec3
  position_mm: Vec3
  rotation_deg: Vec3
  color_hint: ColorHint
  pins: ScenePin[]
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
  brief?: Brief | null
  prior_art?: PriorArt | null
  design?: Design | null
  bom?: Bom | null
  learning?: Learning | null
  scene?: Scene | null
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
