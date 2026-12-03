# The Forge POC Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A local web app where a build idea runs through a LangGraph pipeline of Claude-powered specialist nodes and the result (brief, prior art, design, BOM, assessment, guide, learning, 3D scene, printable enclosure) shows in a holographic HUD.

**Architecture:** Python FastAPI backend runs a LangGraph `StateGraph` (intake → research → design → {source_parts, learn, scene, cad} → assess → guide), streaming stage events over SSE and saving projects as JSON. React + react-three-fiber frontend renders a hologram workspace and HUD panels. A `MockLLM` serves a canned "plant watering station" project so everything works without an API key.

**Tech Stack:** Python 3.12, uv, FastAPI, sse-starlette, LangGraph, anthropic SDK, Pydantic v2, pytest, build123d (optional extra) · Vite, React, TypeScript, three, @react-three/fiber, @react-three/drei, @react-three/postprocessing, zustand, vitest.

**Spec:** `docs/superpowers/specs/2026-12-03-the-forge-design.md` — read §5 (architecture, data model, nodes, CAD sandbox, API) and §6 (UI) before starting any task. The data model in §5.2 is the contract between backend and frontend; field names must match exactly.

## Global Constraints

- Repo root `D:\Projects\the-forge`; backend in `backend/`, frontend in `frontend/`. Windows 11 dev machine; commands must work in Git Bash and PowerShell.
- Python pinned to 3.12 (`uv python pin 3.12`); run everything with `uv run` from `backend/`.
- Claude model default `claude-opus-5-5`; per-stage override env `FORGE_MODEL_<STAGE>` (stage upper-cased, e.g. `FORGE_MODEL_DESIGN`). Never send `temperature`, `top_p`, `top_k`, `budget_tokens`, or `thinking: {type: "disabled"}`; never force `tool_choice` `any`/`tool`; no assistant prefill.
- Web search tool literal: `{"type": "web_search_20260209", "name": "web_search", "max_uses": N}`; loop while `stop_reason == "pause_turn"` (max 5 continues) by appending `{"role": "assistant", "content": response.content}` and re-sending.
- Structured output: `client.messages.parse(..., output_format=<PydanticModel>)` → `response.parsed_output`; `output_config={"effort": <effort>}`; `max_tokens=16000`. Check `stop_reason == "refusal"` before reading output → raise `StageError`.
- Demo mode when `FORGE_MOCK=1` or neither `ANTHROPIC_API_KEY` nor `ANTHROPIC_AUTH_TOKEN` is set.
- Backend at `http://127.0.0.1:8000`, all routes under `/api`; frontend dev server `http://localhost:5173` proxies `/api`.
- `data/` (projects, inventory) lives at `backend/data/`, git-ignored. Override with env `FORGE_DATA_DIR`.
- Currency default `EUR`. Prices always labelled as estimates.
- Colours: bg `#02060c`, cyan `#3fd8ff`, amber `#ffb347`, green `#5dffa8`, red `#ff5d6c`, violet `#b18cff`.
- Commit after each task with a conventional message ending in `Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>`.

## Review Focus

1. **A stage fails mid-run (network error, refusal, bad JSON)** → that stage shows `error` with a message, dependants show `skipped`, independent stages still finish, project status ends `done` (with errors) not stuck at `running`. Test in Task 3 (`test_failing_stage_isolated`).
2. **Browser connects to SSE after the run already finished** (or reconnects) → it immediately receives the current full project and a `done` event. Test in Task 5 (`test_events_after_completion`).
3. **AI-generated CAD script tries to escape** (`import os`, `open(...)`, `__import__`, `().__class__`) → rejected before execution with a readable error. Test in Task 4 (`test_validator_rejects_*`).
4. **Project with partial data opened in UI** (e.g. no `cad`, no `scene`, `bom.items` empty, `unit_price` null) → panels show "not available" states; 3D canvas shows only the grid; nothing crashes. Test in Task 7 (`explode.test.ts` empty-scene case) and manual check in Task 9.
5. **build123d not installed** → `/api/health` reports `cad_available: false`, cad stage `skipped` with "install the cad extra (uv sync --extra cad)", rest of pipeline completes. Test in Task 4 (`test_run_cad_unavailable`).

---

### Task 1: Backend scaffold, data models, store

**Files:**
- Create: `backend/pyproject.toml`, `backend/.python-version`, `backend/forge/__init__.py`, `backend/forge/models.py`, `backend/forge/store.py`, `backend/tests/test_models.py`, `backend/tests/test_store.py`, `.gitignore` (root: `backend/data/`, `.venv/`, `__pycache__/`, `node_modules/`, `frontend/dist/`, `*.egg-info/`)

**Interfaces:**
- Produces (`forge/models.py`): every Pydantic model in spec §5.2 with exactly those field names, plus:
  - `StageName = Literal["intake","research","design","source_parts","learn","scene","cad","assess","guide"]` and `STAGES: list[StageName]` in that order.
  - `StageStatus(state: Literal["pending","running","done","error","skipped"]="pending", message: str="", started_at: datetime|None=None, finished_at: datetime|None=None)`
  - `Project(id: str, title: str, prompt: str, created_at: datetime, status: Literal["running","done","error"], stages: dict[str, StageStatus], mock: bool, brief: Brief|None=None, prior_art: PriorArt|None=None, design: Design|None=None, bom: Bom|None=None, learning: Learning|None=None, scene: Scene|None=None, cad: Cad|None=None, assessment: Assessment|None=None, guide: Guide|None=None)`
  - `CadDraft(part_name: str, description: str, script: str, print_settings: PrintSettings)` — what the LLM returns for the cad stage; `Cad` adds `stl_url`, `glb_url`, `error`.
  - `ProjectSummary(id, title, status, created_at)`; `InventoryItem(name, qty: int = 1, notes: str = "")`; `Inventory(items: list[InventoryItem] = [])`.
  - `new_project(prompt: str, mock: bool) -> Project` (id = 8-char uuid hex, title = prompt truncated to 60 chars, all stages pending, status running).
- Produces (`forge/store.py`): `class Store(root: Path)` with `save(project: Project) -> None` (atomic write: temp file + `os.replace`), `load(id: str) -> Project` (raises `KeyError` if missing), `list() -> list[ProjectSummary]` (newest first), `project_dir(id) -> Path`, `cad_dir(id) -> Path` (created on demand), `load_inventory() -> Inventory` (empty if no file), `save_inventory(inv: Inventory) -> None`. `default_store() -> Store` uses `FORGE_DATA_DIR` or `backend/data`.

- [ ] **Step 1:** `cd backend && uv init --lib --name forge` (or hand-write pyproject), `uv python pin 3.12`, add deps: `uv add fastapi "uvicorn[standard]" sse-starlette langgraph anthropic "pydantic>=2"`; dev: `uv add --dev pytest pytest-asyncio httpx`; optional: `uv add --optional cad build123d`. Set `[tool.pytest.ini_options] asyncio_mode = "auto"`, `testpaths = ["tests"]`.
- [ ] **Step 2: Write failing tests** — `test_models.py`: `test_new_project_has_all_stages_pending` (keys == STAGES, all `pending`, status `running`); `test_project_roundtrip_json` (`Project.model_validate_json(p.model_dump_json()) == p`). `test_store.py` (use `tmp_path`): `test_save_load_roundtrip`, `test_load_missing_raises_keyerror`, `test_list_newest_first`, `test_inventory_default_empty_then_roundtrip`.
- [ ] **Step 3:** Run `uv run pytest -q` → fails (imports).
- [ ] **Step 4:** Implement `models.py` and `store.py` per Interfaces.
- [ ] **Step 5:** `uv run pytest -q` → all pass.
- [ ] **Step 6:** Commit `feat(backend): scaffold, data models and JSON store`.

### Task 2: Demo fixtures + LLM layer

**Files:**
- Create: `backend/forge/fixtures/plant_waterer/{intake,research,design,source_parts,learn,scene,cad,assess,guide}.json`, `backend/forge/llm.py`, `backend/tests/test_fixtures.py`, `backend/tests/test_llm.py`

**Interfaces:**
- Consumes: models from Task 1.
- Produces (`forge/llm.py`):
  - `class StageError(Exception)` and `class StageSkipped(Exception)` (stage cannot run, e.g. CAD extra missing).
  - `class LLM(Protocol)`: `async def structured(self, *, stage: str, system: str, prompt: str, schema: type[T], effort: str = "medium") -> T` and `async def research(self, *, stage: str, system: str, prompt: str, max_searches: int = 6, allowed_domains: list[str] | None = None) -> str`.
  - `class MockLLM`: `structured` loads `fixtures/plant_waterer/<stage>.json` and returns `schema.model_validate(data)` after `asyncio.sleep(random.uniform(0.6, 1.5))` (sleep scaled by env `FORGE_MOCK_DELAY`, default `1.0`; tests set `0`); `research` returns `"[demo mode] research notes for <stage>"`. Unknown stage → `StageError`.
  - `class AnthropicLLM(client: anthropic.AsyncAnthropic | None = None)`: `structured` → `client.messages.parse` per Global Constraints, model from `model_for(stage)`; `research` → `client.messages.create` with the web_search tool (`allowed_domains` passed through when given), pause_turn loop, returns joined `text` blocks. Refusal → `StageError("Claude declined this step (<category>)")`. Wrap `anthropic.APIError` in `StageError` with the message. If the installed SDK supports it (check `inspect.signature`), add `betas=["server-side-fallback-2026-07-01"], fallbacks="default"` via `client.beta.messages`; otherwise omit and leave a one-line comment.
  - `model_for(stage: str) -> str` (env override else `claude-opus-5-5`); `is_mock_mode() -> bool`; `get_llm() -> LLM`.
- Fixture content: a realistic "Smart plant watering station" (ESP32 DevKit V1, 2× capacitive soil moisture sensor v1.2, 5 V mini submersible pump, IRLZ44N logic-level MOSFET + 1N5819 flyback diode + 220 Ω gate + 10 kΩ pull-down, XKC-Y25 non-contact water level sensor or float switch, 5 V 2 A USB-C supply, silicone tubing 1 m, jumper wires, perfboard, 3D-printed enclosure). ≥5 prior-art items, ≥4 learning topics each with 2 resources (real well-known URLs: e.g. Random Nerd Tutorials, Last Minute Engineers, YouTube channel pages), BOM with sample EUR prices and `disclaimer: "Sample prices (demo mode) — verify before buying"`, assessment (score ~78, moderate, ~8 h, hazards: water near electronics, pump dry-run), guide with 8–10 steps each with `checkpoint`. Scene: every design component as a part, laid out on a ~200×150 mm bench, sensible `size_mm`, pins whose names match `Design.connections`; wires for every connection. `cad.json` is a `CadDraft` with a real build123d script defining `def build()` returning a box enclosure (~110×80×45 mm, 2 mm walls, open top lip, USB slot, 2 cable holes, 4 M3 standoffs) using only `build123d` and `math`.

- [ ] **Step 1: Write failing tests** — `test_fixtures.py`: `test_each_fixture_validates` (parametrize stage→schema: intake→Brief, research→PriorArt, design→Design, source_parts→Bom, learn→Learning, scene→Scene, cad→CadDraft, assess→Assessment, guide→Guide); `test_scene_wires_reference_existing_parts_and_pins`; `test_guide_parts_used_exist_in_design`. `test_llm.py`: `test_mock_structured_returns_model` (FORGE_MOCK_DELAY=0); `test_mock_unknown_stage_raises`; `test_is_mock_mode_without_key` (monkeypatch env empty → True); `test_model_for_env_override`.
- [ ] **Step 2:** `uv run pytest -q` → new tests fail.
- [ ] **Step 3:** Write fixtures and `llm.py`.
- [ ] **Step 4:** `uv run pytest -q` → pass.
- [ ] **Step 5:** Commit `feat(backend): LLM layer and plant-waterer demo fixtures`.

### Task 3: Pipeline nodes, prompts, LangGraph graph, runner

**Files:**
- Create: `backend/forge/prompts.py`, `backend/forge/nodes/__init__.py`, `backend/forge/nodes/{intake,research,design,source_parts,learn,scene,cad,assess,guide}.py`, `backend/forge/graph.py`, `backend/forge/runner.py`, `backend/tests/test_graph.py`

**Interfaces:**
- Consumes: Task 1 models/store, Task 2 `LLM`, `StageError`; Task 4's `run_cad` (`forge.cad.runner.run_cad`) — implement Task 4 before this task.
- Produces:
  - `Emit = Callable[[str, StageStatus], Awaitable[None]]`.
  - `NodeCtx(llm: LLM, store: Store, project_id: str, inventory: Inventory, emit: Emit)` dataclass, passed via `config["configurable"]["ctx"]`.
  - `ForgeState(TypedDict, total=False)`: `prompt: str`, one key per output (`brief`, `prior_art`, `design`, `bom`, `learning`, `scene`, `cad`, `assessment`, `guide`), and `stages: Annotated[dict[str, StageStatus], merge_dicts]` (reducer merges, so parallel nodes don't conflict).
  - Each `nodes/<stage>.py` exports `async def run(state: ForgeState, ctx: NodeCtx) -> dict` returning `{<output_key>: Model}`. `graph.py` wraps each with `stage_node(name, fn, requires: list[str])`: if any required key missing → stage `skipped` ("needs <keys>"); else emit `running`, call fn, emit `done`; on any exception emit `error` with `str(exc)` and return no output. Returned dict always includes `stages: {name: status}`.
  - `requires`: research←brief; design←brief; source_parts←design; learn←design; scene←design; cad←design; assess←design; guide←design.
  - `build_graph() -> CompiledStateGraph` with edges: START→intake→research→design; design→source_parts, learn, scene, cad; those four→assess (join); assess→guide→END.
  - `prompts.py`: one `SYSTEM_<STAGE>` string per stage and `def user_prompt(stage: str, state: ForgeState, inventory: Inventory) -> str` that serialises the inputs the stage needs (JSON of upstream models). Shared persona: expert electronics mentor for a hobbyist; safety-first; prefer common hobby parts (ESP32/Arduino/Raspberry Pi Pico ecosystems); use owned inventory parts when suitable. Stage specifics: research searches for similar products and DIY projects (Hackaday, Instructables, GitHub, YouTube); source_parts searches each part on hobby retailers (AliExpress, Amazon, DigiKey, Mouser, Adafruit, SparkFun, Pimoroni, Berrybase) and records URL + unit price + vendor, EUR; learn picks concepts a <skill_level> builder likely lacks and finds videos/articles; scene must place parts within x∈[-100,100], z∈[-75,75] mm, y=0 on the bench, sizes realistic, pin names identical to design connections; cad writes build123d per spec §5.4 rules (only `build123d`/`math`, `def build()`).
  - Search nodes (`research`, `source_parts`, `learn`) call `ctx.llm.research(...)` then `ctx.llm.structured(...)` with the notes appended to the prompt.
  - `cad` node: `draft = await llm.structured(stage="cad", schema=CadDraft)`; `result = await run_cad(draft.script, store.cad_dir(id))`; on failure retry once by asking the LLM to fix the script with the error text; return `Cad(...)` with `stl_url=f"/api/projects/{id}/files/enclosure.stl"` etc. when files exist. If CAD is unavailable, raise `StageSkipped("install the cad extra (uv sync --extra cad)")` — `stage_node` maps `StageSkipped` to `skipped`.
  - `source_parts` node marks `owned=True` for components whose name fuzzy-matches an inventory item (case-insensitive substring either way) and computes `total_estimate` and `total_excluding_owned` in code (don't trust the LLM's sums).
  - `runner.py`: `async def run_project(project: Project, *, llm: LLM, store: Store, emit_event: Callable[[dict], Awaitable[None]]) -> Project` — streams `graph.astream(..., stream_mode="updates")`, after each update merges outputs + stages into the Project, saves it, and calls `emit_event({"type": "project", "project": project.model_dump(mode="json")})`; stage changes call `emit_event({"type": "stage", "stage": name, **status})`. At the end sets status `done` (or `error` if intake failed), saves, emits `{"type": "done"}`.

- [ ] **Step 1: Write failing tests** (`test_graph.py`, mock LLM, `FORGE_MOCK_DELAY=0`, `tmp_path` store):
  - `test_mock_run_completes_all_stages` — every stage `done` except `cad` which is `done` or `skipped` (depending on build123d), all outputs set, status `done`, project saved on disk.
  - `test_events_emitted_in_order` — first event for `intake` is `running`; last event type `done`; `guide` done after `assess` done.
  - `test_failing_stage_isolated` — LLM subclass raising `StageError` for `learn` → learn `error`, others `done`, status `done`.
  - `test_intake_failure_skips_everything` — intake error → all other stages `skipped`, status `error`.
  - `test_owned_inventory_marks_bom` — inventory `[{"name": "ESP32"}]` → BOM item for ESP32 `owned=True` and `total_excluding_owned < total_estimate`.
- [ ] **Step 2:** Run → fail.
- [ ] **Step 3:** Implement prompts, nodes, graph, runner.
- [ ] **Step 4:** `uv run pytest -q` → pass.
- [ ] **Step 5:** Commit `feat(backend): LangGraph pipeline with specialist nodes`.

### Task 4: CAD sandbox

**Files:**
- Create: `backend/forge/cad/__init__.py`, `backend/forge/cad/validate.py`, `backend/forge/cad/harness.py`, `backend/forge/cad/runner.py`, `backend/tests/test_cad.py`

**Interfaces:**
- Produces:
  - `validate_script(src: str) -> list[str]` — empty list = OK. Rejects: syntax errors; imports other than `build123d`/`math` (incl. `from x import`); names `open, exec, eval, compile, __import__, globals, locals, vars, getattr, setattr, delattr, input, breakpoint, os, sys, subprocess, socket, shutil, pathlib, importlib`; any attribute starting with `_`; missing top-level `def build`.
  - `cad_available() -> bool` (`importlib.util.find_spec("build123d") is not None`).
  - `CadRunResult(ok: bool, stl_path: Path|None, glb_path: Path|None, error: str)` dataclass.
  - `async def run_cad(script: str, out_dir: Path, timeout: float = 60.0) -> CadRunResult` — validate; write `out_dir/enclosure_script.py`; run `[sys.executable, "-m", "forge.cad.harness", script_path, out_dir]` via `asyncio.create_subprocess_exec` with timeout (kill on timeout → error "timed out"); expects `enclosure.stl` and `enclosure.glb`. If `not cad_available()` raise `forge.llm.StageSkipped`.
  - `harness.py` `main(script_path, out_dir)`: load the script as a module via `runpy.run_path`, call `build()`, export with build123d `export_stl(part, path)` and `export_gltf(part, path, binary=True)`; on exception print traceback to stderr and exit 1. (Confirm export function names against the installed build123d; adapt if renamed.)

- [ ] **Step 1: Write failing tests**: `test_validator_accepts_fixture_script` (fixture `cad.json` script); `test_validator_rejects_os_import`; `test_validator_rejects_open_call`; `test_validator_rejects_dunder_attr` (`().__class__`); `test_validator_requires_build`; `test_run_cad_unavailable` (monkeypatch `cad_available` → False → `StageSkipped`); `test_run_cad_fixture_produces_files` (`pytest.mark.skipif(not cad_available())`).
- [ ] **Step 2:** Run → fail.
- [ ] **Step 3:** Implement. Then `uv sync --extra cad` and run the fixture test for real; fix the fixture script if build123d rejects it.
- [ ] **Step 4:** `uv run pytest -q` → pass (fixture test should run, not skip, after installing the extra).
- [ ] **Step 5:** Commit `feat(backend): sandboxed build123d CAD runner`.

### Task 5: FastAPI app + SSE

**Files:**
- Create: `backend/forge/app.py`, `backend/forge/events.py`, `backend/tests/test_api.py`

**Interfaces:**
- Consumes: Store, runner `run_project`, `get_llm`, `is_mock_mode`, `cad_available`.
- Produces: routes exactly as spec §5.5.
  - `events.py`: `class EventBus` — `async publish(project_id: str, event: dict)`, `subscribe(project_id) -> AsyncIterator[dict]` (per-subscriber `asyncio.Queue`, unsubscribed on exit).
  - `POST /api/projects` body `{"prompt": str}` (400 if blank after strip) → `new_project`, save, `asyncio.create_task(run_project(...))` keeping a reference in `app.state.tasks`, return the Project.
  - `GET /api/projects/{id}/events` (sse-starlette `EventSourceResponse`): first send `event: project` with the current project; if status is not `running`, send `event: done` and close; else forward bus events (`event` = event `type`, `data` = JSON) until `done`. Send a ping every 15 s (sse-starlette `ping=15`).
  - `GET /api/projects/{id}/files/{name}`: only names matching `^[\w.-]+\.(stl|glb)$` from `cad_dir`; 404 otherwise.
  - Inventory GET/PUT with the `Inventory` model. `GET /api/health` → `{"mock": bool, "cad_available": bool}`.
  - CORS allow `http://localhost:5173`. `create_app(store: Store | None = None, llm: LLM | None = None) -> FastAPI`; module-level `app = create_app()`.
  - On startup: any saved project left `running` (server restarted mid-run) → mark `error` with message "interrupted".

- [ ] **Step 1: Write failing tests** (httpx `AsyncClient` + `ASGITransport`, mock LLM, delay 0, tmp store): `test_health`; `test_create_and_get_project`; `test_create_blank_prompt_400`; `test_events_after_completion` (create, wait until done via polling GET, then read events stream: first `project`, then `done`); `test_file_route_rejects_traversal` (`..%2Fproject.json` → 404); `test_inventory_roundtrip`.
- [ ] **Step 2:** Run → fail.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** `uv run pytest -q` → pass. Smoke: `uv run uvicorn forge.app:app --port 8000` and `curl -s localhost:8000/api/health`.
- [ ] **Step 5:** Commit `feat(backend): REST + SSE API`.

### Task 6: Frontend scaffold, types, API client, store, HUD shell

**Files:**
- Create: `frontend/` via `npm create vite@latest frontend -- --template react-ts`; `frontend/vite.config.ts` (proxy `/api` → `http://127.0.0.1:8000`, vitest config), `frontend/src/types.ts`, `frontend/src/api.ts`, `frontend/src/store.ts`, `frontend/src/App.tsx`, `frontend/src/styles/hud.css`, `frontend/src/hud/{TopBar,MissionPanel,PipelineTracker,ProjectList,InfoPanel,BottomBar}.tsx`, `frontend/src/hud/tabs/{PartsTab,GuideTab,AssessTab,LearnTab,PriorArtTab,InventoryTab}.tsx`, `frontend/index.html` (Google Fonts: Orbitron, Rajdhani, JetBrains Mono).
- Deps: `three @react-three/fiber @react-three/drei @react-three/postprocessing zustand`; dev `@types/three vitest`.

**Interfaces:**
- `types.ts`: TS interfaces mirroring spec §5.2 exactly (snake_case field names as the API returns them), `STAGES` array in pipeline order, `StageName`.
- `api.ts`: `getHealth()`, `listProjects()`, `getProject(id)`, `createProject(prompt)`, `getInventory()`, `putInventory(inv)`, `subscribe(id, handlers: {onProject(p), onStage(e), onDone()}) -> () => void` (EventSource on `/api/projects/{id}/events`, listens to `project`, `stage`, `done`; closes on `done`).
- `store.ts` (zustand) state: `health`, `projects: ProjectSummary[]`, `project: Project|null`, `selectedPartId: string|null`, `hoveredPartId`, `explode: number` (0..1), `showEnclosure: boolean` (default true), `autoRotate: boolean` (default true), `tab: "parts"|"guide"|"assess"|"learn"|"prior"|"owned"`; actions `openProject(id)`, `forge(prompt)` (create + subscribe), `selectPart(id|null)`, setters.
- Layout per spec §6: grid with left column 300 px (MissionPanel: textarea + "FORGE ▸" button disabled while running, PipelineTracker, ProjectList), centre = canvas slot (`<div id="holo-slot">` placeholder until Task 7 provides `<HoloCanvas/>`), right column 380 px (InfoPanel with tabs), bottom bar across centre (explode slider, enclosure toggle, STL download link `project.cad.stl_url` disabled if missing, auto-rotate toggle). TopBar: logo "◢ THE FORGE", project title, `DEMO` badge when `health.mock`.
- Tabs render all fields from the models; empty/missing data shows a muted "awaiting <stage>…" (running) or "not available" message. PartsTab: rows with qty, price, vendor, link ↗, owned badge, total + total excluding owned + disclaimer; clicking a row selects the part. GuideTab: steps with checkbox (localStorage key `forge:guide:<projectId>`), details, amber warning boxes, checkpoint line, parts chips (click → select). AssessTab: circular score gauge (SVG), difficulty, hours, cost, risks (severity colour), hazards (red), skill gaps, tools required/optional, verdict. LearnTab, PriorArtTab: cards with links (`target="_blank" rel="noreferrer"`). InventoryTab: editable list, save → `putInventory`.
- Styles: glass panels (`background: rgba(8,24,40,.55)`, `backdrop-filter: blur(6px)`, 1px cyan border at 35% alpha, corner bracket pseudo-elements, faint scanline overlay via repeating-linear-gradient), glow text-shadow on headings, spinner/pulse for running stages.

- [ ] **Step 1:** Scaffold + deps; `npm run build` passes on the template.
- [ ] **Step 2:** Write types, api, store, HUD components, CSS.
- [ ] **Step 3:** `npx tsc --noEmit -p tsconfig.app.json` and `npm run build` → no errors.
- [ ] **Step 4:** Commit `feat(frontend): HUD shell, API client and store`.

### Task 7: Hologram 3D workspace

**Files:**
- Create: `frontend/src/three/{HoloCanvas,HoloMaterial,PartMesh,Wire,Enclosure,HoloGrid}.tsx`, `frontend/src/three/explode.ts`, `frontend/src/three/explode.test.ts`; Modify: `frontend/src/App.tsx` (mount `<HoloCanvas/>` in the centre slot).

**Interfaces:**
- `explode.ts`: `MM = 0.01` (1 mm → 0.01 scene units); `assemblyCenter(parts: ScenePart[]): [number,number,number]`; `explodedPosition(part: ScenePart, center, factor: number): [number,number,number]` = `position_mm*MM + normalize(position_mm*MM − center + [0, 0.5, 0]) * factor * 1.2` (the +y bias lifts parts upward; if the offset is zero use `[0,1,0]`); `pinWorldPosition(part, pinName, center, factor) -> [x,y,z]` = exploded part position + rotated `offset_mm*MM` (part centre if pin missing).
- `explode.test.ts` (vitest): `factor 0 returns original position`; `factor 1 moves part away from center`; `missing pin falls back to part center`; `empty parts list center is origin`.
- `HoloMaterial.tsx`: drei `shaderMaterial` — Fresnel rim glow (cyan or `color_hint`), animated horizontal scanlines (`uTime`), base alpha ~0.25, additive blending, `depthWrite=false`, `side=DoubleSide`; uniforms `uColor`, `uTime`, `uHighlight` (0..1 brightens when hovered/selected).
- `PartMesh.tsx`: geometry by `shape` (`board` = thin box), `HoloMaterial` + drei `<Edges>` in the same colour, floating label (drei `<Html>` or `<Text>`), position animated toward `explodedPosition` with damping (`useFrame` lerp), hover → `hoveredPartId`, click → `selectPart`.
- `Wire.tsx`: `CatmullRomCurve3` from pin A to pin B with a raised mid-point (arc), `TubeGeometry` radius 0.004, colour by signal (power red, ground #6b7b8c, data/i2c/spi/uart cyan, analog green, pwm amber, other violet), emissive; recomputed each frame from exploded pin positions.
- `Enclosure.tsx`: `useGLTF(project.cad.glb_url)`; render as wireframe ghost (cyan, opacity 0.15) + edges; build123d exports in mm, so scale by `MM`; centre it on the assembly centre; hidden when `showEnclosure` false or no `glb_url`; wrapped in an error boundary so a bad file doesn't crash the canvas.
- `HoloCanvas.tsx`: `<Canvas>` with dark background `#02060c`, camera `[2.2, 1.6, 2.2]` fov 40, `OrbitControls` (autoRotate from store, speed 0.6), `HoloGrid` (drei `Grid`, cyan, fade), ambient light, `EffectComposer` with `Bloom` (intensity ~1.2, luminanceThreshold ~0.1) and subtle `Vignette`; parts + wires from `project.scene`; enclosure. Click on empty space clears selection.

- [ ] **Step 1:** Write `explode.test.ts`; `npx vitest run` → fails.
- [ ] **Step 2:** Implement `explode.ts`; vitest → pass.
- [ ] **Step 3:** Implement the three components; mount in App.
- [ ] **Step 4:** `npx tsc --noEmit -p tsconfig.app.json`, `npx vitest run`, `npm run build` → clean.
- [ ] **Step 5:** Commit `feat(frontend): hologram 3D workspace with exploded view`.

### Task 8: Dev launch config + README

**Files:**
- Create: `.claude/launch.json` (configs `backend`: `uv` `["run","--directory","backend","uvicorn","forge.app:app","--port","8000"]` port 8000; `frontend`: `npm` `["--prefix","frontend","run","dev"]` port 5173); Modify: `README.md` (what it is, screenshot placeholder, quick start: `cd backend && uv sync --extra cad`, `uv run uvicorn forge.app:app --port 8000`; `cd frontend && npm install && npm run dev`; API key via `ANTHROPIC_API_KEY` else demo mode; `FORGE_MODEL_<STAGE>`; links to spec and plan).
- [ ] **Step 1:** Write files. **Step 2:** Commit `docs: README and launch config`.

### Task 9: End-to-end verification (controller, not a subagent)

- [ ] Start both servers via preview tools; open `http://localhost:5173`.
- [ ] Submit "Smart plant watering station" in demo mode: pipeline animates stage by stage; all tabs populate; 3D scene shows parts + wires; explode slider separates parts and wires follow; enclosure ghost visible; STL downloads; selecting a BOM row highlights the 3D part.
- [ ] Reload page and re-open the project from the list (SSE late-join path).
- [ ] Check browser console and backend logs for errors; screenshot for the user.
