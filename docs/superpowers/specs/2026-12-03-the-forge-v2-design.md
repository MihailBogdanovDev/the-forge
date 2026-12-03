# The Forge v2: reliable runs, live log, assembled 3D, realistic mode

Date: 2026-12-03. Builds on `2026-12-03-the-forge-design.md` (v1). The user approved all six items and asked for
autonomous build ("implement all three plus the three previous ideas with your proposed solutions").

## 1. Why

The first live run failed at the design stage with
`Invalid JSON: EOF while parsing a string at line 1 column 5915`. Cause: `max_tokens=16000` includes adaptive
thinking (always on for `claude-opus-5-5`; effort is the only control). At effort `high` the model spent most of the cap
thinking, its JSON was cut off at about 1.5k output tokens, and every later stage was skipped as "needs design". The user
also could not see what was happening, and could not retry without paying for the whole run again.

Separately, the 3D bench showed parts spread out with the enclosure beside them, so the user "had no idea how this is
supposed to look". They want:
- the build fully assembled, coming apart as they drag
- the hologram look as a switch
- more realistic components

## 2. Goals

1. **Output budget:** no stage fails because thinking ate its output budget.
2. **Retry:**
   - automatic, once, for truncated or invalid output
   - manual RETRY that reruns only the stages that did not finish, and keeps the finished ones
3. **Live log:** a terminal-style log drawer showing every stage, model call, web search, retry, error and cost, live
   and saved with the project. The run cost is shown in the top bar.
4. **Assembled view:**
   - slider at 0: the build is fully assembled: parts inside the printed case, lid on, external parts in context (soil
     sensor in a pot, pump in a tank)
   - dragging: the lid lifts, then parts come out in disassembly order and land on the bench in labelled layout
   - each guide step can show the build at that step
5. **Render mode:** HOLOGRAM / REALISTIC toggle, remembered across reloads.
6. **Realistic parts:** recognisable procedural 3D models for common hobby parts. They are used in both modes: hologram
   materials in one, PBR materials in the other.

### Non-goals (this round)

- downloaded or third-party 3D model files: licensing, and downloads need the user's OK
- AI image-to-3D
- STEP import
- animation of how the device *operates* (water flowing, signals): noted as a follow-up

### Anti-goals

- paying twice for stages that already succeeded
- a log that hides the real error text
- an assembled view in which parts float outside the case

## 3. Decisions

### 3.1 Output budget and auto-retry (`backend/forge/llm.py`)

**Streaming.**
- All Anthropic calls stream: `client.beta.messages.stream(...)`, then `await stream.get_final_message()`.
- The SDK refuses non-streaming requests with a large `max_tokens`, raising `ValueError` above about 21k.
- SDK facts (anthropic 2.16, verified):
  - `AsyncMessages.stream` accepts `output_format`, `output_config`, `betas`, `fallbacks` and `thinking`.
  - `ParsedBetaMessage.parsed_output` exists.
  - On `content_block_stop`, the stream calls `parse_text(text, output_format)`. With truncated JSON this raises a
    pydantic `ValidationError` (or `ValueError`) inside the stream, **before** the `message_delta` that carries
    `stop_reason=max_tokens`. Treat any such parse exception as "truncated or invalid output".

**Caps.** `max_tokens` per stage, in `STAGE_MAX_TOKENS` in `llm.py`:

| Stages | Cap |
|---|---|
| design, guide | 48_000 |
| assess, scene, cad | 32_000 |
| intake, research (structured and text) | 24_000 |
| source_parts, learn | 32_000 |

**Auto-retry.**
- When output is truncated (`stop_reason == "max_tokens"`, or the parse exception above) or `parsed_output is None`:
  - retry **once** with the cap doubled, up to the model maximum of 128_000
  - log a warning first
- If the retry also fails, raise `StageError` with a human message, for example
  `"Design ran out of output room twice (48k, then 96k tokens). Try RETRY, or lower effort."`
- `AsyncAnthropic(max_retries=4)` covers transient 5xx/529 errors and connection errors.
- Refusal handling stays as it is.

**Research calls.** `research()`, the web search text call, streams too. It keeps the `pause_turn` loop.

### 3.2 Usage and cost (`backend/forge/pricing.py`, models)

**`Usage` model:**
```python
class Usage(BaseModel):
    input_tokens: int = 0
    output_tokens: int = 0       # includes thinking
    thinking_tokens: int = 0     # usage.output_tokens_details.thinking_tokens when present
    web_searches: int = 0        # usage.server_tool_use.web_search_requests
    cost_usd: float = 0.0        # estimate at list price
```

**Where it is stored:**
- `StageStatus.usage: Usage | None = None`
- `StageStatus.attempt: int = 1`
- `Project.usage: Usage = Usage()`, the run total, summed across stages and retries

**Prices** (USD per MTok in/out, from the claude-api skill, 2026-12):

| Model | In | Out |
|---|---|---|
| claude-opus-5-5 | 4 | 20 |
| claude-sonnet-5-5 | 2 | 10 |
| claude-haiku-5-5 | 0.10 | 0.50 |
| claude-opus-5 | 5 | 25 |
| claude-fable-5-2 | 8 | 40 |

- Web search costs $0.01 per search.
- Unknown model: cost 0, and log "price unknown".
- Prompt caching is not used, so cache fields are ignored.
- Mock mode: usage all zero.

### 3.3 Live log (`backend/forge/logbus.py`, `app.py`, `runner.py`)

**Log entry:**
```python
class LogEntry(BaseModel):
    seq: int                     # per project, starts at 1, strictly increasing
    ts: datetime
    stage: str | None = None     # None for pipeline-level lines
    level: Literal["info", "warn", "error", "debug"] = "info"
    msg: str
    data: dict = {}
```

**Plumbing:**
- `forge/logbus.py` holds a `ContextVar` with the current `ProjectLog` and a `ContextVar` with the current stage name.
- `stage_node` sets the stage var.
- `ProjectLog.log(level, msg, **data)` appends to `data/projects/{id}/log.jsonl`, keeps `seq`, and emits the SSE event
  `{"type": "log", ...LogEntry}`.
- A helper `log(level, msg, **data)` reads both vars and is a no-op outside a run. LLM code uses it.
- Restarts and retries continue `seq` from the file.

**API:**
- `GET /api/projects/{id}/log` returns `list[LogEntry]` (`[]` if there is no file).
- The SSE stream also carries `log` events.
- The client loads the history once, then dedups live events by `seq`.

**Lines that must be logged** (wording is free; the data keys are fixed where named):

| When | Lines |
|---|---|
| pipeline | run started (prompt); run finished (status, total cost); stop requested; retry started (which stages) |
| stage | started; skipped (why); done (`duration_s`); error (full message) |
| LLM call | `→ {model} · effort {e} · cap {n}k`; progress every ~10 s while streaming (`elapsed_s`, `chars`); done (`duration_s`, `input_tokens`, `output_tokens`, `thinking_tokens`, `web_searches`, `cost_usd`); warn on truncation and retry; error with the full API error text |
| web search | `search: "<query>"` each time a `server_tool_use` block completes (the query is in its input) |
| CAD | validation problems; subprocess run time; ok/fail with stderr tail; fallback template used |
| mock mode | `mock · fixture {stage}.json`, so the drawer works in demo |

### 3.4 Retry / resume (`app.py`, `runner.py`, `graph.py`)

**`POST /api/projects/{id}/retry`:**
- 409 if the project is running, 404 if it is unknown
- otherwise 202, returning the project with status `running`

**Stage handling:**
- Stages whose state is `done` are **kept**: their outputs stay in the project.
- Every other stage (error, skipped, pending, or interrupted/stopped) resets to `pending` with `attempt += 1`. Its
  output field is cleared (set to `None`).
- `run_project(project, ..., keep: set[str])` seeds the graph input with the kept outputs.
- `stage_node` returns `{}` for kept stages, so the graph still runs its edges. It emits nothing and logs nothing.

**Interactions:**
- A stopped run can be resumed the same way.
- Stop (`/stop`) keeps working, and works on a retry run too.

### 3.5 Assembly scene (Scene v2) — the contract (`models.py`; mirrored in `frontend/src/types.ts`)

**Frames.** Scene frame as in v1: millimetres, **Y up**, y=0 is the bench surface.

**`ScenePart` keeps every v1 field.** `position_mm` / `rotation_deg` now mean the **bench (exploded) layout**. It adds:
```python
model: PartModel = "generic_box"          # library key, see 3.7
assembled_position_mm: list[float] | None = None   # None -> same as position_mm (v1 projects)
assembled_rotation_deg: list[float] | None = None
mount: Literal["enclosure", "lid", "external"] = "enclosure"
explode_order: int = 0                    # 0 comes out first after the lid; equal numbers move together
is_context: bool = False                  # scenery that is not bought: plant pot, water tank. Not in BOM.
```

**`Scene` adds:**
```python
enclosure: EnclosureSpec | None = None

class EnclosureSpec(BaseModel):
    center_mm: list[float]        # scene position of the BASE's bottom-centre: [x, 0, z]
    outer_mm: list[float]         # [width X, height Y (base + lid), depth Z]
    wall_mm: float = 2.0
    lid_height_mm: float = 8.0    # top slab of outer height that is the lid
    standoffs: list[Standoff] = []    # scene frame
    cutouts: list[Cutout] = []

class Standoff(BaseModel):
    position_mm: list[float]      # [x, z] scene frame (bench plane)
    height_mm: float = 5.0
    hole_d_mm: float = 2.5

class Cutout(BaseModel):
    name: str                     # "USB-C", "tubing", "sensor cable"
    face: Literal["+x", "-x", "+z", "-z", "+y", "-y"]   # scene frame; +y is the lid top
    center_mm: list[float]        # [u, v] on that face, from the face centre, mm
    size_mm: list[float]          # [w, h]; circle uses w as diameter
    shape: Literal["rect", "circle"] = "rect"
```

**Rules the scene prompt states.** The validator in `nodes/scene.py` enforces them, by clamping and fixing, never by
failing:
- every `mount=enclosure` part's assembled box lies inside the enclosure's inner volume (outer minus wall, below the lid)
- assembled parts do not overlap: check AABB, nudge on overlap
- `mount=lid` parts (displays, buttons) sit on or in the lid
- external parts and `is_context` props sit outside the case, near it, on the bench (sensor probe inside the pot,
  pump inside the tank)
- the bench layout (`position_mm`) sits on the +X side of the enclosure with a 60 mm gap and does not overlap
- wires (v1) are unchanged

**Graph change.**
- `design → {source_parts, learn, scene}`, then `scene → cad`.
- The join waits for `source_parts`, `learn` and `cad`, then `assess → guide`.
- CAD needs the scene's enclosure spec, so it runs after scene.
- `REQUIRES["cad"] = ["scene"]`. If the scene has no enclosure, CAD falls back to sizing from the parts' bench extents,
  as in v1.

**Guide link.** `GuideStep.assembly_parts: list[str] = []` holds the scene part ids that this step puts into their
assembled place. The guide prompt receives the scene part ids.

### 3.6 CAD v2 (`backend/forge/cad/*`, `nodes/cad.py`)

**Coordinate conversion.**
- build123d is Z-up; the GLB is rotated `Axis.X, -90` (v1).
- CAD (x, y, z) maps to scene (x, z, -y) relative to `enclosure.center_mm`.
- Python helper `enclosure_brief(scene) -> str` (in `forge/cad/brief.py`) converts the spec, standoffs and cutouts into
  the **CAD frame**, with explicit numbers: box centred on XY, bottom at z=0, outer [W, D, H], and faces named
  ±X/±Y/±Z in the CAD frame.
- The LLM never converts coordinates itself.

**Script contract.**
- `def build()` returns either one `Part` (base only, v1-compatible) or `{"base": Part, "lid": Part}`.
- The lid is modelled **in its assembled position**, sitting on the base.

**Harness exports:**
- `enclosure.stl` + `enclosure.glb` (base)
- `lid.stl` + `lid.glb` (when a lid is present)
- STL stays print-oriented. Rotating the lid flat for printing is a note in print settings, not geometry.

**`Cad` adds:** `lid_stl_url: str | None`, `lid_glb_url: str | None`, and `fallback: bool = False`.

**Deterministic fallback.**
- If the LLM script fails validation or running twice, `forge/cad/template.py` builds a parametric base + lid from the
  spec: walls, lid lip, standoffs, rect/circle cutouts.
- It runs through the same harness, so an enclosure always exists when build123d is installed.
- It sets `fallback=True` and logs a warning. The stage then is `done`, with a message saying the template was used.

### 3.7 Part model library (`frontend/src/three/models/`)

**`PartModel`** is a `Literal` in Python, so structured outputs constrain the choice. It is mirrored as a TS union:

| Group | Keys |
|---|---|
| boards | `esp32_devkit` `arduino_uno` `arduino_nano` `pi_pico` `generic_mcu_board` `breadboard_half` `perfboard` `relay_module` `buck_converter` `sensor_module` `soil_sensor_capacitive` |
| displays | `display_oled` `display_eink` `display_lcd1602` |
| discrete | `mosfet_to220` `resistor` `diode` `capacitor_electrolytic` `led_5mm` `push_button` `potentiometer` `buzzer` |
| motion | `pump_submersible` `dc_motor` `servo_sg90` |
| power | `usb_c_psu` `battery_18650` `battery_holder` `lipo_pouch` |
| connectors | `terminal_block` `jst_connector` `wire_bundle` `tubing` |
| context | `plant_pot` `water_tank` |
| fallbacks | `generic_box` `generic_cylinder` `generic_board` |

**Model builders.**
- Each key maps to a React component built from three.js primitives and **parametric in `size_mm`**: details are placed
  proportionally, never stretched.
- Each sub-mesh carries a material **role**: `pcb`, `pcb_blue`, `pcb_black`, `metal`, `copper`, `chip`,
  `plastic_black`, `plastic_white`, `plastic_color`, `rubber`, `glass`, `screen`, `water`, `soil`, `ceramic`.
- An unknown key falls back by `shape` (box, cylinder or board) to the generic builders.

**Materials by mode:**
- **Hologram:** every role uses the existing holo shader, tinted by `color_hint`. Role sets opacity and edge strength.
  Metal and chips read brighter; pcb is fainter.
- **Realistic:** `MeshStandardMaterial` / `MeshPhysicalMaterial` per role. Examples: pcb green `#1f6b3a`, metal
  `#c8ccd0` metalness 1 roughness 0.3, chip `#151515`, glass transmission.

### 3.8 Render modes (`frontend`)

- `renderMode: 'holo' | 'real'` in the store, persisted in `localStorage` under the key `forge.renderMode`.
- Top bar toggle: `◈ HOLOGRAM` / `◼ REALISTIC`.

| Element | Hologram (v1 look, unchanged) | Realistic |
|---|---|---|
| lighting | as v1 | hemisphere + directional key with soft shadows, and drei `<Environment>` built from local `<Lightformer>`s (no network HDRI) |
| bloom | as v1 | off |
| grid and background | holo grid and particles | neutral dark studio floor with contact shadows; grid faint |
| enclosure | as v1 | frosted translucent PLA (`MeshPhysicalMaterial`, transmission ~0.6, roughness 0.5) so the inside is visible, plus an "x-ray" checkbox for 0.15 opacity |
| wires | glowing tubes | insulated wires coloured by signal (power red, ground black, data yellow, i2c blue, etc.) |

The HUD panels keep their Jarvis style in both modes.

### 3.9 Assembly animation (`frontend/src/three/assembly.ts`, pure and unit-tested)

**Slider and timing.**
- The slider value s ∈ [0, 1] (the existing explode slider, relabelled ASSEMBLED ↔ EXPLODED).
- The lid is group −1. Parts are grouped by `explode_order` ascending. G groups get equal windows of s.
- Within a part's window, local t ∈ [0, 1] is eased (smoothstep) and drives the motion.

**Motion path.**

| t | Motion |
|---|---|
| 0–0.4 | lift straight up (+Y) from the assembled pose to `liftY = enclosure top + 30 mm + part height`; external parts lift 20 mm |
| 0.4–1 | travel to the bench pose (`position_mm`) along a gentle arc |

Rotation slerps from the assembled to the bench rotation over 0.4–1.

**Other behaviour:**
- **Lid:** lifts +Y by 1.5 × outer height over its window, then slides +X slightly.
- **Base:** stays put.
- **Context props:** stay put.
- **Fallback:** parts without `assembled_position_mm` (v1 projects) use the v1 radial explode.
- **Wires** follow the pins every frame (v1 `pinWorldPosition`, now fed the animated pose).
- **Labels:**
  - assembled (s < 0.15): only the enclosure, lid-mounted parts and external parts
  - otherwise: v1 rules
- **Camera:** auto-fit over both the assembled and the exploded bounds, so dragging does not need re-framing.
- **Step view:**
  - each guide step gets a `▶ SHOW` button
  - clicking it animates every part to t = 0 if it is installed at or before that step (it is in the `assembly_parts`
    of steps ≤ n), otherwise to t = 1
  - the lid closes only at the last step that installs anything; parts never installed by any step count as installed
    at the end
  - moving the slider leaves step view

### 3.10 Log drawer, retry button, cost (`frontend`)

**Log drawer.**
- A bottom drawer over the 3D viewport, toggled by a `▤ LOG` button in the bottom bar and the `L` key (not while typing
  in a field).
- Height is 38% of the viewport, with a dark glass panel and monospaced text.
- Columns: time `HH:MM:SS`, stage (padded, coloured by stage state), message; data key/values are dimmed.
- Level colours: info cyan, warn amber, error red, debug grey.
- It auto-scrolls unless the user has scrolled up; a "↓ live" pill jumps back.
- Stage filter chips (ALL plus each stage), a "copy log" button, and an unread error count badge on the `▤ LOG` button.

**Retry button.**
- `↻ RETRY` on each errored or skipped stage row in the pipeline panel, and `↻ RETRY FAILED` under the pipeline
  when the project status is error.
- It calls `/retry`, then re-subscribes.

**Cost.** The top bar shows `$0.84` (from `project.usage.cost_usd`), and its tooltip shows the token breakdown. It is
hidden in mock mode, where the cost is always 0.

## 4. Builder's calls (mine; the user can override)

- **Disassembly path:** "lift then travel to bench" rather than straight-line explode vectors. It reads as real
  disassembly, and it reuses the v1 bench layout as the exploded state.
- **Realistic models:** procedural models built in code, not downloaded models. This avoids licences and downloads, and
  the models scale to any `size_mm`. The library covers about 35 common hobby parts plus generic fallbacks.
- **CAD fallback:** a parametric template guarantees an enclosure. The AI-written script is still tried first.
- **Retry:** reruns every non-done stage, not a user-picked stage.
- **Cost:** a list-price estimate, labelled as such.

## 5. Follow-ups (not this round)

- an animation of how the device operates
- real manufacturer models (KiCad / SnapMagic STEP converted via build123d)
- AI image-to-3D
- a double-click guard on FORGE
- code-splitting the 1.4 MB bundle
