# The Forge — Design Spec

Date: 2026-12-03 · Status: POC design (user approved building a first POC while away; open questions at the end)

## 1. Intent

A personal "workshop Jarvis". The user says what they want to build with electronics; a team of AI
agents researches it, designs it, prices it, judges how realistic it is, and teaches the user how to
build it. A holographic 3D workspace shows the parts and how they connect, can explode the assembly,
and shows AI-generated 3D-printable parts (enclosures, brackets) that can be exported as STL.

**Why:** the user wants to plan, build *and learn* electronics. The tool is for the user alone for now
("for me for now only"), possibly for others later.

**Visual identity:** Tony Stark building the Iron Man suit — cyan/blue holograms, glowing wireframes,
floating glass HUD panels, exploded assemblies hanging in the air.

### Goals (POC)
1. Type a build idea → watch a multi-stage AI pipeline run live in the HUD.
2. Output per project:
   - **Brief** — refined goal, constraints, assumptions, skill level.
   - **Prior art** — similar products and community projects with links.
   - **Design** — components, how they connect (pins/signals), power notes, firmware outline.
   - **BOM** — parts with quantities, listing links, unit prices, currency, total estimate; parts the
     user already owns are marked and excluded from the total.
   - **Feasibility** — score 0–100, difficulty, time estimate, risks, skill gaps.
   - **Tools** — required and nice-to-have tools.
   - **Build guide** — ordered steps with sub-tasks, warnings, and which parts each step uses.
   - **Learning resources** — videos/articles for concepts new to the user.
   - **3D scene** — parts as holographic objects with wires; assemble/explode.
   - **Printable part** — one AI-generated enclosure (build123d script → STL), shown in the scene,
     downloadable.
3. "Parts I own" inventory that the pipeline takes into account.
4. Projects saved to disk and re-openable.
5. Runs with **no API key** in demo mode (canned plant-waterer project) so the UI is always usable.

### Non-goals (POC)
- Accounts, hosting, multi-user. (Keep backend/frontend separable so it can come later.)
- PCB/schematic capture (KiCad export), circuit simulation.
- Real manufacturer 3D models (STEP→GLB). POC uses parametric primitives.
- Guaranteed-accurate prices. Prices are "found on <date>, verify before buying".
- Refining a project by chatting ("make it cheaper") — designed for, built after the POC.
- Sending files to a printer / slicer integration.

### Anti-goals
- A chat box that dumps a wall of text. The output must be structured, visual, browsable.
- Confidently wrong safety info (mains voltage, Li-ion). Feasibility must flag hazards loudly.
- Executing arbitrary AI-generated code unguarded on the user's PC.

## 2. Test case (until the user supplies one)

**"Smart plant watering station"** — keeps 1–3 houseplants watered automatically, reports soil
moisture to the phone over Wi-Fi, warns when the water tank is low.

Why this one: beginner-to-intermediate, ~10 parts, ~€30–50, exercises every stage: sensors (capacitive
soil moisture, float switch), an actuator (5 V pump via MOSFET), a microcontroller (ESP32), power,
firmware, a 3D-printed enclosure, and learning topics (analog reading, MOSFET switching, flyback diode,
Wi-Fi/MQTT or Home Assistant).

## 3. Research summary (2026-12-03)

- **Prior art:** pro EDA tools do pieces — Flux (AI EDA, live BOM pricing from DigiKey/Mouser/LCSC),
  Circuit Mind (schematic + BOM generation for engineers), CELUS (agent plans architecture & parts),
  SnapMagic (part search/CAD inside EDA). None target hobbyists end-to-end with learning + build guide +
  3D. Beginner tutorial sites (CircuitPath, Makerspaces) are static. → The gap is real.
- **AI → printable parts:** the reliable path is *LLM writes parametric CAD code* (build123d / CadQuery
  / OpenSCAD) → STEP/STL. Text-to-mesh is for looks only. `earthtojake/text-to-cad` (MIT, build123d)
  is the reference harness; it recommends build123d over CadQuery and verifying dimensions after
  generation.
- **Part prices:** Nexar (Octopart) GraphQL — free evaluation ~100 matched parts; DigiKey and Mouser
  have their own APIs; AliExpress/Amazon have no practical API. → POC uses Claude web search; a
  `PriceProvider` interface leaves room for Nexar/DigiKey/Mouser adapters.
- **3D look:** react-three-fiber + drei; a Fresnel/scanline holographic shader
  (`ektogamat/threejs-holographic-material` shows the technique) + bloom post-processing.
- **Agent framework:** LangGraph = explicit graph, any model, good streaming/state; Claude Agent SDK =
  autonomous loop with built-in tools, Claude-only. A deterministic pipeline with a few tool-using
  steps fits LangGraph better.

## 4. Approaches considered

| | Approach | Trade-off |
|---|---|---|
| A | **One ReAct agent** with tools (search, price, cad, …) that decides everything | Least code; unpredictable order, long context, hard to show progress per stage, hard to test |
| B | **Fully autonomous multi-agent crew** (supervisor + specialists chatting) | Flexible; expensive, slow, non-deterministic, overkill for a fixed workflow |
| C | **LangGraph pipeline of specialist nodes** — fixed stages, parallel fan-out, each node a single structured call or a small tool loop (web search) | Predictable, streamable, testable, cheap to re-run one stage; less "free-form" |

**Chosen: C.** The workflow is known in advance (brief → research → design → {parts, learning, CAD,
scene} → assess → guide). Nodes that need the web run a short tool loop with Claude's server-side web
search ("ReAct inside a node"); everything else is a single structured-output call. Each node is a
"specialist agent" in the UI.

## 5. Architecture

```
┌──────────────── frontend (Vite + React + TS) ────────────────┐
│  HoloCanvas (r3f)    HUD panels      PipelineTracker          │
│        ▲ scene.json      ▲ project.json     ▲ SSE events      │
└────────┼─────────────────┼──────────────────┼────────────────┘
         │ REST + SSE  http://127.0.0.1:8000/api
┌────────┴─────────────── backend (FastAPI) ───────────────────┐
│  routes: projects, runs (SSE), inventory, files               │
│  forge/graph.py  LangGraph StateGraph                          │
│    intake → research → design ─┬─ source_parts ─┐             │
│                                ├─ learn ─────────┤→ assess → guide → END
│                                ├─ scene ─────────┤             │
│                                └─ cad ───────────┘             │
│  forge/llm.py   Anthropic SDK wrapper (+ MockLLM)             │
│  forge/cad/runner.py  sandboxed build123d subprocess          │
│  forge/store.py  JSON files under data/                       │
└───────────────────────────────────────────────────────────────┘
```

### 5.1 Stack (builder's call, stated)
- **Backend:** Python 3.12, `uv`, FastAPI + uvicorn, `sse-starlette`, LangGraph, `anthropic` SDK
  (direct — not langchain-anthropic), Pydantic v2, pytest. Optional extra `cad`: `build123d`.
- **Frontend:** Vite, React 18, TypeScript, `three`, `@react-three/fiber`, `@react-three/drei`,
  `@react-three/postprocessing`, `zustand`. Plain CSS (CSS variables) — no Tailwind.
  Fonts: Orbitron (headings), Rajdhani (UI), JetBrains Mono (numbers) via Google Fonts.
- **Models:** `claude-opus-5-5` for every stage by default, adaptive thinking (default), `effort`
  per stage (`high` for design/assess/guide, `medium` for research/extraction). Overridable per stage
  via env `FORGE_MODEL_<STAGE>`. Server-side refusal fallback enabled
  (`betas=["server-side-fallback-2026-07-01"]`, `fallbacks="default"`).
- **Web search:** Claude server tool `{"type": "web_search_20260209", "name": "web_search", "max_uses": N}`.
  One credential only (Anthropic). Handle `pause_turn` by re-sending.
- **Credentials:** standard SDK resolution (`ANTHROPIC_API_KEY` or `ant auth login`). If none →
  demo mode automatically. `FORGE_MOCK=1` forces demo mode.

### 5.2 Data model (Pydantic, `backend/forge/models.py`) — the contract shared with the frontend

```
Project { id, title, prompt, created_at, status: "running"|"done"|"error",
          stages: {stage_name: StageStatus{state: pending|running|done|error|skipped, message, started_at, finished_at}},
          brief?, prior_art?, design?, bom?, learning?, scene?, cad?, assessment?, guide? , mock: bool }

Brief { title, goal, requirements[], constraints[], assumptions[], skill_level: beginner|intermediate|advanced,
        owned_parts_used[] }
PriorArt { items: [{ title, url, kind: product|project|video|article, summary, takeaways[] }] }
Design { summary, components: [Component], connections: [Connection], power_notes, firmware_outline[], safety_notes[] }
  Component { id (slug), name, role, category: microcontroller|sensor|actuator|power|passive|module|mechanical|display|connector,
              key_specs: {str:str}, qty, owned: bool, size_mm: [w,h,d] }
  Connection { from_component, from_pin, to_component, to_pin, signal: power|ground|data|analog|pwm|i2c|spi|uart|other, note }
Bom { currency: "EUR", items: [BomItem], total_estimate, total_excluding_owned, priced_on (date), disclaimer }
  BomItem { component_id, name, qty, unit_price?, currency, vendor, url?, alternatives: [{vendor,url,unit_price}], owned, notes }
Learning { topics: [{ topic, why_it_matters, resources: [{title, url, kind: video|article|docs, minutes?}] }] }
Scene { parts: [ScenePart], wires: [SceneWire] }
  ScenePart { id (= component id or "enclosure"), label, shape: box|cylinder|board, size_mm[w,h,d], position_mm[x,y,z],
              rotation_deg[x,y,z], color_hint: cyan|amber|green|red|violet, pins: [{name, offset_mm[x,y,z]}] }
  SceneWire { from_part, from_pin, to_part, to_pin, signal }
Cad { part_name, description, script (build123d source), stl_url?, glb_url?, error?, print_settings: {material, layer_height_mm, infill_pct, supports} }
Assessment { feasibility_score 0-100, difficulty: easy|moderate|hard|expert, estimated_hours, estimated_cost,
             risks: [{risk, severity: low|medium|high, mitigation}], skill_gaps[], hazards[],
             tools_required: [{name, why, est_price?}], tools_optional: [...] , verdict (1–2 sentences) }
Guide { steps: [{ n, title, summary, details[] (markdown bullets), parts_used[component ids], tools_used[], warnings[],
                  checkpoint (how to test this step), minutes }] }
Inventory { items: [{ name, qty, notes }] }
```

### 5.3 Pipeline nodes (`backend/forge/nodes/`)
Each node: `async def run(state, ctx) -> dict` returning the slice it owns; marks its stage
running/done/error; on error the stage is `error` and dependants that cannot run are `skipped`, the
rest continue.

| Node | Input | How | Output |
|---|---|---|---|
| intake | prompt, inventory | 1 structured call | Brief |
| research | Brief | web-search loop (max_uses 6) → notes → structured extract | PriorArt |
| design | Brief, PriorArt | 1 structured call, effort high | Design |
| source_parts | Design | web-search loop per batch (max_uses ~12) → extract | Bom (owned items price 0 / excluded) |
| learn | Brief, Design | web-search loop (bias youtube.com + tutorial sites) → extract | Learning |
| scene | Design | 1 structured call: lay out parts on a ~200×150 mm "bench", pin offsets | Scene |
| cad | Brief, Design | 1 structured call → build123d script → sandbox run → STL/GLB | Cad |
| assess | Brief, Design, Bom | 1 structured call | Assessment |
| guide | everything | 1 structured call, effort high | Guide |

Fan-out: after `design`, run `source_parts`, `learn`, `scene`, `cad` in parallel; join; then
`assess` → `guide`.

Two-phase search nodes: phase 1 `messages.create` with the web_search tool, prompt asks for notes with
URLs; loop on `pause_turn`. Phase 2 `messages.parse(output_format=Model)` turns notes into the schema
(structured outputs and citations don't mix, hence two calls).

### 5.4 CAD sandbox (`forge/cad/runner.py`)
- LLM must output a script defining `def build() -> Part` using only `build123d` and `math`.
- Before running: parse with `ast`; reject any import other than `build123d`/`math`, any name in a
  denylist (`open`, `exec`, `eval`, `__import__`, `os`, `sys`, `subprocess`, `socket`, …),
  any dunder attribute access.
- Run in a separate `python` subprocess (same venv), cwd = project's cad dir, 60 s timeout; a fixed
  harness imports the script, calls `build()`, exports `enclosure.stl` and `enclosure.glb`
  (build123d `export_stl`, `export_gltf`).
- If `build123d` is not installed: stage `skipped` with message "install the cad extra".
- One retry: on failure, feed the error back to the LLM once.

### 5.5 Persistence & API
- `data/projects/<id>/project.json`, `data/projects/<id>/cad/*`, `data/inventory.json`. `data/` git-ignored.
- `GET  /api/health` → `{ mock: bool, cad_available: bool }`
- `GET  /api/projects` → list (id, title, status, created_at)
- `POST /api/projects {prompt}` → creates project, starts run in background, returns Project
- `GET  /api/projects/{id}` → Project
- `GET  /api/projects/{id}/events` → SSE: `stage` events `{stage, state, message}`, `project` event with
  full Project on each stage completion, `done`/`error`.
- `GET  /api/projects/{id}/files/{name}` → STL/GLB download
- `GET/PUT /api/inventory`
- CORS for `http://localhost:5173`. Vite dev proxy `/api` → backend.

### 5.6 Demo mode
`MockLLM` returns stage outputs from `backend/forge/fixtures/plant_waterer/*.json` with 0.6–1.5 s
delays, so the pipeline animation is real. The fixture CAD script is a real build123d enclosure
(box with lid lip, sensor cable hole, USB slot, mounting bosses) executed by the real runner when
build123d is installed. Fixture prices are labelled "sample prices".

## 6. UI

```
┌──────────────────────────────────────────────────────────────────────────────────┐
│ ◢ THE FORGE   ▸ project: Smart plant watering station        [DEMO]  ⟳ 12:04     │
├──────────────┬───────────────────────────────────────────────┬───────────────────┤
│ MISSION      │                                               │ [PARTS][GUIDE]    │
│ > describe…  │          ·  ·  hologram grid  ·  ·            │ [ASSESS][LEARN]   │
│ [ FORGE ▸ ]  │        ┌───┐   ~~~wire~~~   ┌──────┐          │ [PRIOR][OWNED]    │
│              │        │ESP│───────────────│ pump │          │ ───────────────   │
│ PIPELINE     │        └───┘     ┌────┐     └──────┘          │ ESP32 DevKit  x1  │
│ ✔ brief      │           ╲      │MOSF│                       │ €6.90  ↗ link     │
│ ✔ research   │            ╲─────└────┘   [enclosure ghost]   │ Soil sensor  x2   │
│ ◉ design ▓▓░ │                                               │ €3.20  ↗ link     │
│ ○ parts      │                                               │ …                 │
│ ○ learn …    │                                               │ TOTAL  €38.40     │
│ PROJECTS     ├───────────────────────────────────────────────┤                   │
│ • plant…     │ ◀ ASSEMBLED ━━━━━●━━━━ EXPLODED ▶  [◇ enclosure] [⬇ STL]  ⟲ auto  │
└──────────────┴───────────────────────────────────────────────┴───────────────────┘
```

- Background near-black navy `#02060c`; primary hologram cyan `#3fd8ff`; accents amber `#ffb347`
  (warnings), green `#5dffa8` (owned/done), red `#ff5d6c` (hazards). Glass panels: translucent fill,
  1px cyan border, corner brackets, subtle scanlines, glow text.
- 3D: parts as translucent Fresnel-glow meshes with bright edges (`Edges`), floating labels
  (`Html`/`Text`), wires as glowing `CatmullRomCurve3` tubes coloured by signal, holographic grid floor,
  slow auto-rotate, bloom. Explode slider: each part moves along (part centre − assembly centre),
  normalised, × factor; wires follow pins. Hover = highlight + tooltip; click part = select → BOM row
  and guide steps using it highlight. Enclosure from GLB rendered as wireframe ghost around the parts.
- Pipeline tracker: each stage row shows a spinner/progress pulse while running, ✔ when done, error
  in red with message.
- Guide tab: steps with checkboxes (persisted in localStorage per project), warnings in amber boxes,
  "parts used" chips that highlight in 3D.

## 7. Repo layout

```
the-forge/
  README.md
  backend/  pyproject.toml  forge/{app.py, graph.py, llm.py, models.py, store.py, prompts.py,
            nodes/*.py, cad/{runner.py, harness.py}, fixtures/plant_waterer/*}  tests/
  frontend/ package.json  vite.config.ts  src/{main.tsx, App.tsx, api.ts, store.ts, types.ts,
            hud/*, three/*, styles/*}
  docs/superpowers/{specs,plans}/
  .claude/launch.json
```

## 8. Testing
- Backend: pytest. Models round-trip; graph runs end-to-end in mock mode producing a complete Project;
  store read/write; CAD AST validator rejects bad scripts and accepts the fixture; CAD runner executes
  fixture (skipped if build123d missing); SSE endpoint streams stage events (httpx test client).
- Frontend: `tsc --noEmit` + `vite build`; manual/browser verification in demo mode (pipeline animates,
  scene renders, explode works, tabs populated, STL downloads).

## 9. Builder's calls (made without the user — check these)
1. LangGraph pipeline with search-loop nodes, not one ReAct agent or an autonomous crew.
2. Claude web search for prices/links (no Nexar/DigiKey keys yet); prices flagged as estimates.
3. Opus 5.5 for every stage; per-stage env override.
4. Primitives instead of real component 3D models in the POC.
5. build123d (not OpenSCAD/CadQuery) for printable parts; one enclosure per project.
6. EUR as default currency. (User location unknown — easy to change.)
7. Local-only, no auth; `data/` on disk.

## 10. Open questions for the user
- Real test case to replace the plant waterer.
- Preferred shops (AliExpress? Amazon? a local store?) and currency/country — drives price sourcing.
- Do you own a 3D printer (which)? Changes print settings and whether to target its bed size.
- How deep should guides go by default (assume zero knowledge vs. some)?
