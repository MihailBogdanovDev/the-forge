// Dev-only fixture: lets the UI be built/checked without the backend. Load with ?sample=1
// (?sample=running shows the pipeline mid-run, ?sample=partial shows a project with missing data).
import type { LogEntry, LogLevel, Project, StageName, StageStatus, Usage } from '../types'
import { STAGES } from '../types'

const T0 = '2026-12-03T10:00:00Z'
const st = (state: StageStatus['state'], message = ''): StageStatus => ({
  state,
  message,
  started_at: T0,
  finished_at: state === 'done' ? T0 : null,
})

const allDone = Object.fromEntries(STAGES.map((s) => [s, st('done')])) as Record<StageName, StageStatus>

export const sampleProject: Project = {
  id: 'sample01',
  title: 'Smart plant watering station',
  prompt:
    'Smart plant watering station: keeps 1-3 houseplants watered automatically, reports soil moisture to my phone over Wi-Fi and warns when the water tank is low.',
  created_at: T0,
  status: 'done',
  mock: false, // sample shows the cost badge; real projects hide it in mock mode
  usage: { input_tokens: 61_240, output_tokens: 38_905, thinking_tokens: 21_300, web_searches: 6, cost_usd: 1.22 } satisfies Usage,
  stages: allDone,
  brief: {
    title: 'Smart plant watering station',
    goal: 'Water up to three houseplants automatically from a small tank, report soil moisture over Wi-Fi and warn when the tank is nearly empty.',
    requirements: [
      'Measure soil moisture on 2 plants',
      'Switch a 5 V pump on demand',
      'Detect low water level without touching the water',
      'Publish readings over Wi-Fi (MQTT / Home Assistant)',
    ],
    constraints: ['Powered from a USB-C 5 V charger', 'Budget under EUR 50', 'No mains wiring'],
    assumptions: ['Beginner with a soldering iron', 'Has a 3D printer for the enclosure'],
    skill_level: 'beginner',
    owned_parts_used: ['Jumper wires'],
  },
  prior_art: {
    items: [
      {
        title: 'Self-watering plant system with ESP32',
        url: 'https://randomnerdtutorials.com/',
        kind: 'project',
        summary: 'Tutorial using a capacitive sensor and a relay-driven pump with a web dashboard.',
        takeaways: ['Use capacitive, not resistive sensors', 'Add hysteresis to avoid pump chatter'],
      },
      {
        title: 'Xiaomi Mi Flora plant sensor',
        url: 'https://www.xiaomi.com/',
        kind: 'product',
        summary: 'Commercial BLE soil sensor; monitoring only, no watering.',
        takeaways: ['Battery life matters: deep sleep between readings'],
      },
    ],
  },
  design: {
    summary:
      'An ESP32 reads two capacitive soil sensors and a non-contact water level sensor. A logic-level MOSFET switches a 5 V pump with a flyback diode. Everything runs from one USB-C 5 V supply.',
    components: [
      { id: 'esp32', name: 'ESP32 DevKit V1', role: 'Brains and Wi-Fi', category: 'microcontroller', key_specs: { Voltage: '3.3 V logic', Wifi: '802.11 b/g/n' }, qty: 1, owned: false, size_mm: [52, 10, 28] },
      { id: 'soil_1', name: 'Capacitive soil sensor v1.2 (A)', role: 'Moisture plant 1', category: 'sensor', key_specs: { Output: 'analog 0-3 V' }, qty: 1, owned: false, size_mm: [23, 3, 98] },
      { id: 'soil_2', name: 'Capacitive soil sensor v1.2 (B)', role: 'Moisture plant 2', category: 'sensor', key_specs: { Output: 'analog 0-3 V' }, qty: 1, owned: false, size_mm: [23, 3, 98] },
      { id: 'pump', name: '5 V mini submersible pump', role: 'Moves water', category: 'actuator', key_specs: { Current: '~200 mA', Flow: '80 L/h' }, qty: 1, owned: false, size_mm: [24, 20, 33] },
      { id: 'mosfet', name: 'IRLZ44N MOSFET + 1N5819', role: 'Pump switch', category: 'module', key_specs: { Vgs: 'logic level', Diode: 'flyback' }, qty: 1, owned: true, size_mm: [20, 10, 16] },
      { id: 'level', name: 'XKC-Y25 level sensor', role: 'Tank empty warning', category: 'sensor', key_specs: { Type: 'non-contact capacitive' }, qty: 1, owned: false, size_mm: [28, 8, 14] },
      { id: 'psu', name: '5 V 2 A USB-C supply board', role: 'Power', category: 'power', key_specs: { Output: '5 V / 2 A' }, qty: 1, owned: false, size_mm: [32, 8, 24] },
    ],
    connections: [
      { from_component: 'psu', from_pin: '5V', to_component: 'esp32', to_pin: 'VIN', signal: 'power', note: '' },
      { from_component: 'psu', from_pin: 'GND', to_component: 'esp32', to_pin: 'GND', signal: 'ground', note: '' },
      { from_component: 'psu', from_pin: '5V', to_component: 'pump', to_pin: '+', signal: 'power', note: '' },
      { from_component: 'pump', from_pin: '-', to_component: 'mosfet', to_pin: 'DRAIN', signal: 'power', note: 'Low-side switching' },
      { from_component: 'esp32', from_pin: 'GPIO25', to_component: 'mosfet', to_pin: 'GATE', signal: 'pwm', note: 'Via 220 ohm' },
      { from_component: 'soil_1', from_pin: 'AOUT', to_component: 'esp32', to_pin: 'GPIO34', signal: 'analog', note: '' },
      { from_component: 'soil_2', from_pin: 'AOUT', to_component: 'esp32', to_pin: 'GPIO35', signal: 'analog', note: '' },
      { from_component: 'level', from_pin: 'OUT', to_component: 'esp32', to_pin: 'GPIO27', signal: 'data', note: '' },
    ],
    power_notes: 'Pump draws ~200 mA, ESP32 up to 240 mA during Wi-Fi bursts; a 2 A supply has plenty of margin.',
    firmware_outline: ['Connect to Wi-Fi and MQTT', 'Read soil sensors every 60 s', 'Run pump 5 s when dry', 'Publish level + moisture'],
    safety_notes: ['Keep the supply board and ESP32 above the water line', 'Never dry-run the pump'],
  },
  bom: {
    currency: 'EUR',
    items: [
      { component_id: 'esp32', name: 'ESP32 DevKit V1', qty: 1, unit_price: 6.9, currency: 'EUR', vendor: 'AliExpress', url: 'https://aliexpress.com/', alternatives: [{ vendor: 'Berrybase', url: null, unit_price: 9.5 }], owned: false, notes: '' },
      { component_id: 'soil_1', name: 'Capacitive soil sensor v1.2', qty: 2, unit_price: 3.2, currency: 'EUR', vendor: 'AliExpress', url: 'https://aliexpress.com/', alternatives: [], owned: false, notes: 'Seal the PCB top edge' },
      { component_id: 'pump', name: '5 V mini submersible pump', qty: 1, unit_price: 4.5, currency: 'EUR', vendor: 'Amazon', url: 'https://amazon.de/', alternatives: [], owned: false, notes: '' },
      { component_id: 'mosfet', name: 'IRLZ44N MOSFET + 1N5819', qty: 1, unit_price: 1.4, currency: 'EUR', vendor: 'Mouser', url: 'https://mouser.com/', alternatives: [], owned: true, notes: 'You already own this' },
      { component_id: 'level', name: 'XKC-Y25 level sensor', qty: 1, unit_price: null, currency: 'EUR', vendor: 'AliExpress', url: null, alternatives: [], owned: false, notes: 'Price not found' },
      { component_id: 'psu', name: '5 V 2 A USB-C supply board', qty: 1, unit_price: 5.9, currency: 'EUR', vendor: 'Berrybase', url: 'https://berrybase.de/', alternatives: [], owned: false, notes: '' },
    ],
    total_estimate: 31.2,
    total_excluding_owned: 29.8,
    priced_on: '2026-12-03',
    disclaimer: 'Sample prices (demo mode) - verify before buying',
  },
  learning: {
    topics: [
      {
        topic: 'Reading analog sensors on ESP32',
        why_it_matters: 'Soil sensors output a voltage; ADC1 pins are required while Wi-Fi is on.',
        resources: [
          { title: 'ESP32 ADC explained', url: 'https://randomnerdtutorials.com/', kind: 'article', minutes: 12 },
          { title: 'Analog inputs in 10 minutes', url: 'https://www.youtube.com/', kind: 'video', minutes: 10 },
        ],
      },
      {
        topic: 'Switching loads with a MOSFET',
        why_it_matters: 'GPIO pins cannot drive a pump directly.',
        resources: [{ title: 'MOSFET as a switch', url: 'https://lastminuteengineers.com/', kind: 'article' }],
      },
    ],
  },
  // Scene v2: an assembled plant-waterer. Enclosure 140 x 70 x 95 mm (W x H x D); no CAD GLB, so the viewer draws the placeholder case.
  models: {
    parts: Object.fromEntries(
      ['esp32', 'mosfet', 'psu', 'pump', 'soil_1', 'level', 'tubing'].map((id) => [id, { tier: 'procedural' as const, key: id, glb_url: null, source_url: null, license: null, attribution: null, bbox_mm: null, note: '' }]),
    ),
  },
  scene: {
    enclosure: {
      center_mm: [0, 0, 0],
      outer_mm: [140, 70, 95],
      wall_mm: 2.4,
      lid_height_mm: 8,
      standoffs: [
        { position_mm: [-49, -22], height_mm: 5, hole_d_mm: 2.5 },
        { position_mm: [-7, -22], height_mm: 5, hole_d_mm: 2.5 },
        { position_mm: [-49, -2], height_mm: 5, hole_d_mm: 2.5 },
        { position_mm: [-7, -2], height_mm: 5, hole_d_mm: 2.5 },
        { position_mm: [35, -28], height_mm: 4, hole_d_mm: 2.5 },
        { position_mm: [59, -28], height_mm: 4, hole_d_mm: 2.5 },
        { position_mm: [35, -12], height_mm: 4, hole_d_mm: 2.5 },
        { position_mm: [59, -12], height_mm: 4, hole_d_mm: 2.5 },
      ],
      cutouts: [
        { name: 'USB (ESP32)', face: '-x', center_mm: [-12, -21], size_mm: [9, 5], shape: 'rect' },
        { name: 'USB-C power', face: '+x', center_mm: [-20, -23], size_mm: [10, 5], shape: 'rect' },
        { name: 'sensor cable', face: '-x', center_mm: [20, -20], size_mm: [6, 6], shape: 'circle' },
        { name: 'pump cable', face: '+z', center_mm: [20, -20], size_mm: [6, 6], shape: 'circle' },
      ],
    },
    parts: [
      // inside the case (mount: enclosure)
      { id: 'esp32', label: 'ESP32', model: 'esp32_devkit', shape: 'board', size_mm: [52, 10, 28], position_mm: [185, 5, -45], rotation_deg: [0, 0, 0], assembled_position_mm: [-28, 12.4, -12], assembled_rotation_deg: [0, 0, 0], mount: 'enclosure', explode_order: 3, color_hint: 'cyan', pins: [{ name: 'VIN', offset_mm: [-20.15, 5, -12.3] }, { name: 'GND', offset_mm: [-17.6, 5, -12.3] }, { name: 'GPIO25', offset_mm: [-7.45, 5, 12.3] }, { name: 'GPIO34', offset_mm: [0.17, 5, 12.3] }, { name: 'GPIO35', offset_mm: [2.7, 5, 12.3] }, { name: 'GPIO27', offset_mm: [5.25, 5, 12.3] }] },
      { id: 'mosfet', label: 'MOSFET', model: 'mosfet_to220', shape: 'box', size_mm: [10, 18, 4.6], position_mm: [225, 9, -30], rotation_deg: [0, 0, 0], assembled_position_mm: [15, 11.4, -30], assembled_rotation_deg: [0, 0, 0], mount: 'enclosure', explode_order: 2, color_hint: 'violet', pins: [{ name: 'GATE', offset_mm: [-3.4, -8, 0.3] }, { name: 'DRAIN', offset_mm: [0, -8, 0.3] }] },
      { id: 'psu', label: 'PSU 5V', model: 'usb_c_psu', shape: 'board', size_mm: [32, 8, 24], position_mm: [185, 4, -10], rotation_deg: [0, 0, 0], assembled_position_mm: [47, 10.4, -20], assembled_rotation_deg: [0, 180, 0], mount: 'enclosure', explode_order: 1, color_hint: 'red', pins: [{ name: '5V', offset_mm: [13, -2.2, -4.8] }, { name: 'GND', offset_mm: [13, -2.2, 4.8] }] },
      // outside the case, in their props (mount: external)
      { id: 'pump', label: 'PUMP', model: 'pump_submersible', shape: 'cylinder', size_mm: [24, 20, 33], position_mm: [225, 10, 20], rotation_deg: [0, 0, 0], assembled_position_mm: [10, 12, 105], assembled_rotation_deg: [0, 0, 0], mount: 'external', explode_order: 0, color_hint: 'amber', pins: [{ name: '+', offset_mm: [-2.4, -2, -16.5] }, { name: '-', offset_mm: [2.4, -2, -16.5] }] },
      { id: 'soil_1', label: 'SOIL A', model: 'soil_sensor_capacitive', shape: 'board', size_mm: [23, 8, 98], position_mm: [250, 4, 10], rotation_deg: [0, 0, 0], assembled_position_mm: [-115, 63, 20], assembled_rotation_deg: [-90, 0, 0], mount: 'external', explode_order: 0, color_hint: 'green', pins: [{ name: 'AOUT', offset_mm: [0, 4, 44] }] },
      { id: 'level', label: 'LEVEL', model: 'sensor_module', shape: 'box', size_mm: [28, 8, 14], position_mm: [225, 4, 55], rotation_deg: [0, 0, 0], assembled_position_mm: [54, 40, 105], assembled_rotation_deg: [0, 0, 90], mount: 'external', explode_order: 0, color_hint: 'cyan', pins: [{ name: 'OUT', offset_mm: [-12, 3, 0] }] },
      { id: 'tubing', label: 'TUBING', model: 'tubing', shape: 'cylinder', size_mm: [140, 36, 12], position_mm: [215, 18, 85], rotation_deg: [0, 0, 0], assembled_position_mm: [-57.5, 45, 62.5], assembled_rotation_deg: [0, -36, 0], mount: 'external', explode_order: 0, color_hint: 'cyan', pins: [] },
      // scenery, not bought (is_context)
      { id: 'pot', label: 'PLANT POT', model: 'plant_pot', shape: 'cylinder', size_mm: [70, 62, 70], position_mm: [-115, 31, 20], rotation_deg: [0, 0, 0], assembled_position_mm: [-115, 31, 20], assembled_rotation_deg: [0, 0, 0], mount: 'external', is_context: true, explode_order: 0, color_hint: 'amber', pins: [] },
      { id: 'tank', label: 'WATER TANK', model: 'water_tank', shape: 'box', size_mm: [100, 70, 60], position_mm: [0, 35, 105], rotation_deg: [0, 0, 0], assembled_position_mm: [0, 35, 105], assembled_rotation_deg: [0, 0, 0], mount: 'external', is_context: true, explode_order: 0, color_hint: 'cyan', pins: [] },
    ],
    wires: [
      { from_part: 'psu', from_pin: '5V', to_part: 'esp32', to_pin: 'VIN', signal: 'power' },
      { from_part: 'psu', from_pin: 'GND', to_part: 'esp32', to_pin: 'GND', signal: 'ground' },
      { from_part: 'psu', from_pin: '5V', to_part: 'pump', to_pin: '+', signal: 'power' },
      { from_part: 'pump', from_pin: '-', to_part: 'mosfet', to_pin: 'DRAIN', signal: 'power' },
      { from_part: 'esp32', from_pin: 'GPIO25', to_part: 'mosfet', to_pin: 'GATE', signal: 'pwm' },
      { from_part: 'soil_1', from_pin: 'AOUT', to_part: 'esp32', to_pin: 'GPIO34', signal: 'analog' },
      { from_part: 'level', from_pin: 'OUT', to_part: 'esp32', to_pin: 'GPIO27', signal: 'data' },
    ],
  },
  cad: {
    part_name: 'Enclosure',
    description: 'Box with lid lip, USB slots and two cable holes. (Sample: no GLB, so the viewer draws a placeholder case from the spec.)',
    script: '',
    stl_url: null,
    glb_url: null,
    lid_stl_url: null,
    lid_glb_url: null,
    error: null,
    print_settings: { material: 'PETG', layer_height_mm: 0.2, infill_pct: 20, supports: false },
  },
  assessment: {
    feasibility_score: 78,
    difficulty: 'moderate',
    estimated_hours: 8,
    estimated_cost: 31,
    risks: [
      { risk: 'Sensor corrodes over time', severity: 'medium', mitigation: 'Use capacitive sensors and seal the top edge with epoxy.' },
      { risk: 'Pump runs dry and burns out', severity: 'high', mitigation: 'Level sensor cuts the pump; add a max run time.' },
      { risk: 'Wi-Fi drops', severity: 'low', mitigation: 'Watering logic runs locally.' },
    ],
    skill_gaps: ['Soldering through-hole parts', 'MQTT basics'],
    hazards: ['Water near electronics: keep the PSU above the waterline', 'Pump dry-run'],
    tools_required: [{ name: 'Soldering iron', why: 'Joining wires to the perfboard', est_price: 20 }, { name: 'Multimeter', why: 'Checking continuity and 5 V rail' }],
    tools_optional: [{ name: 'Helping hands', why: 'Holds the board while soldering', est_price: 8 }],
    verdict: 'Very achievable for a beginner with patience; the main risk is water safety, not complexity.',
  },
  guide: {
    steps: [
      { n: 1, title: 'Test the ESP32 on its own', summary: 'Flash a blink sketch before wiring anything.', details: ['Install the ESP32 board package', 'Flash Blink', 'Open the serial monitor at 115200'], parts_used: ['esp32'], assembly_parts: ['esp32'], tools_used: ['USB cable'], warnings: [], checkpoint: 'LED blinks and serial prints.', minutes: 20 },
      { n: 2, title: 'Wire the pump switch', summary: 'MOSFET low-side switch with flyback diode.', details: ['Gate to GPIO25 through 220 ohm', '10 k pull-down gate to GND', 'Diode across the pump, stripe to +'], parts_used: ['mosfet', 'pump', 'esp32'], assembly_parts: ['mosfet', 'pump'], tools_used: ['Soldering iron'], warnings: ['The diode orientation matters; reversed it shorts the supply.', 'Never run the pump dry.'], checkpoint: 'Pump runs for 2 s when GPIO25 goes high.', minutes: 40 },
      { n: 3, title: 'Add the soil sensors', summary: 'Read both sensors and calibrate dry/wet.', details: ['AOUT to GPIO34 / GPIO35', 'Record dry (air) and wet (water) values'], parts_used: ['soil_1', 'soil_2'], assembly_parts: ['soil_1', 'level', 'tubing'], tools_used: ['Multimeter'], warnings: [], checkpoint: 'Values change when you dip a sensor in water.', minutes: 30 },
      { n: 4, title: 'Power it up and close the case', summary: 'Fit the USB-C supply, check the 5 V rail, then snap the lid on.', details: ['Screw the supply board onto its standoffs', 'Measure 5.0 V at the ESP32 VIN pin', 'Route the cables through the cutouts and close the lid'], parts_used: ['psu'], assembly_parts: ['psu'], tools_used: ['Multimeter'], warnings: ['Keep the supply board above the waterline.'], checkpoint: 'Everything runs from the single USB-C cable with the lid closed.', minutes: 25 },
    ],
  },
}

/** Mid-run variant: first stages done, design running, rest pending, outputs not yet there. */
export const sampleRunning: Project = {
  ...sampleProject,
  id: 'sample02',
  status: 'running',
  stages: {
    intake: st('done'),
    research: st('done'),
    design: st('running', 'Choosing components'),
    source_parts: st('pending'),
    learn: st('pending'),
    scene: st('pending'),
    cad: st('pending'),
    assess: st('pending'),
    guide: st('pending'),
  },
  prior_art: null,
  design: null,
  bom: null,
  learning: null,
  scene: null,
  cad: null,
  assessment: null,
  guide: null,
}

/** Partial: errors and nulls everywhere to exercise empty states. */
export const samplePartial: Project = {
  ...sampleProject,
  id: 'sample03',
  stages: { ...allDone, learn: st('error', 'Network error while searching'), cad: st('skipped', 'install the cad extra (uv sync --extra cad)'), scene: st('skipped', 'needs design') },
  bom: { ...sampleProject.bom!, items: [], total_estimate: null, total_excluding_owned: null },
  learning: null,
  scene: null,
  cad: null,
  guide: { steps: [] },
  assessment: null,
}

const T = Date.parse(T0)
const L = (seq: number, dt: number, stage: string | null, level: LogLevel, msg: string, data: Record<string, unknown> = {}): LogEntry => ({
  seq,
  ts: new Date(T + dt * 1000).toISOString(),
  stage,
  level,
  msg,
  data,
})

/** Realistic sample log so the drawer can be checked without a backend (?sample=1). */
export function sampleLog(p: Project): LogEntry[] {
  if (p.id === 'sample02') {
    return [
      L(1, 0, null, 'info', 'run started', { prompt: p.prompt.slice(0, 48) + '...' }),
      L(2, 0, 'intake', 'info', 'stage started'),
      L(3, 1, 'intake', 'info', '→ claude-opus-5-5 · effort medium · cap 24k'),
      L(4, 9, 'intake', 'info', 'done', { duration_s: 8.4, input_tokens: 1180, output_tokens: 940, cost_usd: 0.023 }),
      L(5, 9, 'research', 'info', 'stage started'),
      L(6, 10, 'research', 'info', 'search: "capacitive soil moisture sensor esp32 pump relay"'),
      L(7, 22, 'research', 'info', 'stage done', { duration_s: 13.1 }),
      L(8, 22, 'design', 'info', 'stage started'),
      L(9, 23, 'design', 'info', '→ claude-opus-5-5 · effort high · cap 48k'),
      L(10, 33, 'design', 'info', 'streaming', { elapsed_s: 10, chars: 2310 }),
    ]
  }
  if (p.id === 'sample03') {
    return [
      L(1, 0, null, 'info', 'run started'),
      L(2, 60, 'learn', 'error', 'Network error while searching', { status: 529 }),
      L(3, 61, 'scene', 'warn', 'skipped: needs design'),
      L(4, 62, 'cad', 'warn', 'skipped: install the cad extra (uv sync --extra cad)'),
    ]
  }
  return [
    L(1, 0, null, 'info', 'run started', { prompt: 'Smart plant watering station: keeps 1-3 houseplants...' }),
    L(2, 0, 'intake', 'info', 'stage started'),
    L(3, 1, 'intake', 'info', '→ claude-opus-5-5 · effort medium · cap 24k'),
    L(4, 9, 'intake', 'info', 'done', { duration_s: 8.4, input_tokens: 1180, output_tokens: 940, thinking_tokens: 310, web_searches: 0, cost_usd: 0.023 }),
    L(5, 9, 'intake', 'info', 'stage done', { duration_s: 8.5 }),
    L(6, 9, 'research', 'info', 'stage started'),
    L(7, 10, 'research', 'info', '→ claude-opus-5-5 · effort medium · cap 24k · web_search'),
    L(8, 14, 'research', 'info', 'search: "esp32 plant watering capacitive soil sensor"'),
    L(9, 18, 'research', 'info', 'search: "5V mini submersible pump flyback diode MOSFET"'),
    L(10, 24, 'research', 'info', 'search: "Mi Flora plant sensor teardown"'),
    L(11, 31, 'research', 'info', 'done', { duration_s: 21.2, input_tokens: 9420, output_tokens: 6130, thinking_tokens: 2800, web_searches: 3, cost_usd: 0.19 }),
    L(12, 31, 'research', 'info', 'stage done', { duration_s: 21.3 }),
    L(13, 31, 'design', 'info', 'stage started'),
    L(14, 32, 'design', 'info', '→ claude-opus-5-5 · effort high · cap 48k'),
    L(15, 42, 'design', 'info', 'streaming', { elapsed_s: 10, chars: 1840 }),
    L(16, 52, 'design', 'info', 'streaming', { elapsed_s: 20, chars: 5120 }),
    L(17, 58, 'design', 'warn', 'output truncated at 48k tokens; retrying with 96k cap', { attempt: 1 }),
    L(18, 59, 'design', 'info', '→ claude-opus-5-5 · effort high · cap 96k'),
    L(19, 90, 'design', 'info', 'done', { duration_s: 31.4, input_tokens: 14200, output_tokens: 18600, thinking_tokens: 11200, cost_usd: 0.43 }),
    L(20, 90, 'design', 'info', 'stage done', { duration_s: 59.1, attempt: 2 }),
    L(21, 90, 'source_parts', 'info', 'stage started'),
    L(22, 91, 'learn', 'info', 'stage started'),
    L(23, 91, 'scene', 'info', 'stage started'),
    L(24, 96, 'source_parts', 'info', 'search: "IRLZ44N price"'),
    L(25, 99, 'source_parts', 'info', 'search: "XKC-Y25 level sensor"'),
    L(26, 104, 'scene', 'info', 'stage done', { duration_s: 13.2 }),
    L(27, 104, 'cad', 'info', 'stage started'),
    L(28, 105, 'cad', 'warn', 'script validation failed (attempt 1): forbidden import os'),
    L(29, 118, 'cad', 'error', 'CAD run failed: build123d raised ValueError: fillet radius too large', { stderr_tail: '...' }),
    L(30, 119, 'cad', 'warn', 'fallback template used'),
    L(31, 124, 'cad', 'info', 'stage done', { duration_s: 20.0, fallback: true }),
    L(32, 130, 'assess', 'info', 'stage done', { duration_s: 9.7 }),
    L(33, 150, 'guide', 'info', 'stage done', { duration_s: 20.1 }),
    L(34, 150, null, 'info', 'run finished', { status: 'done', cost_usd: 1.22 }),
  ]
}
