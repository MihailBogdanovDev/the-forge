# Real CAD Part Models (v3) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace procedural part look-alikes with real CAD models (user drop-in → vendor STEP → KiCad → own hobby library → procedural), resolved for free and cached locally.

**Architecture:** A new deterministic `models` stage between `scene` and `cad` resolves each scene part to an `Asset`. STEP files are fetched on demand, converted to GLB in a subprocess with OCP (XCAF reader → glTF writer), and cached under the data dir. They are served statically and rendered by a `CadModel` component that falls back to the v2 procedural model.

**Tech Stack:** Python 3.12, uv, FastAPI, LangGraph, build123d 0.13 / OCP (`STEPCAFControl_Reader`, `RWGltf_CafWriter`), httpx; React 19, r3f 9, drei `useGLTF`, vitest.

**Spec:** `docs/superpowers/specs/2026-12-03-the-forge-real-cad-models-design.md`

## Global Constraints

- No paid APIs, no accounts, and no new LLM calls. The `models` stage costs $0.
- Third-party CAD files are never committed. Commit only `catalog.json`, `kicad_index.json.gz` and our own `library/*.py`.
- Never use a catalog entry whose `license` is missing or `"unknown"`.
- A model failure never fails the run: fall to the next tier and log `warn`.
- Download cap 40 MB, httpx timeout 30 s; conversion subprocess timeout 90 s.
- Mesh budget 150k triangles: deflection 0.05 mm / 0.3 rad, coarsen ×4 up to twice.
- CAD→scene axis map (x, y, z) → (x, z, −y). GLB units are mm, recentred on the bbox centre.
- Size sanity: reject a model if any axis ratio vs the planned `size_mm` (sorted axes) is > 3.
- Cache root `<FORGE_DATA_DIR>/partlib/{raw,glb,meta,user}/`, served at `/partlib/`.
- v1/v2 projects load unchanged. A missing `models` output means procedural.
- Tests never hit the network: fetch goes through an injectable `Fetcher`.

## Review Focus

1. **Offline or GitLab down mid-run**: the stage finishes with every part procedural or B-tier, and the log says why. Test in Task 5.
2. **Hint names a KiCad model that does not exist** (an LLM typo): use the closest name in the same library at cutoff 0.85, else fall through. Never raise. Test in Task 3.
3. **Huge vendor STEP** (≥ 40 MB, or > 150k triangles after two coarsenings): skip by size, or keep with a warning. The UI must not hang. Tests in Tasks 2 and 4.
4. **Same model used by several parts or projects**: convert once. The second resolve is a cache hit with no subprocess. Test in Task 4.
5. **Retry or re-resolve while a conversion runs**: cache writes go to a temp file then `os.replace`, so readers never see half a GLB. Test in Task 2.

---

### Task 1: Data models, stage wiring, prompt hint

**Files:**
- Modify: `backend/forge/models.py`, `backend/forge/graph.py`, `backend/forge/prompts.py`, `backend/forge/nodes/cad.py`, `frontend/src/types.ts`
- Create: `backend/forge/nodes/models.py` (stub: every part procedural)
- Test: `backend/tests/test_models_stage.py`

**Interfaces:**
- Produces:
  - `CadHint(BaseModel)` with `mpn: str | None`, `catalog_key: str | None`, `kicad: str | None`
  - `ScenePart.cad: CadHint | None = None`
  - `Asset(BaseModel)` with `tier: Literal["user", "vendor", "kicad", "library", "procedural"]`, `key: str`, `glb_url: str | None`, `source_url: str | None`, `license: str | None`, `attribution: str | None`, `bbox_mm: list[float] | None`, `note: str = ""`
  - `SceneAssets(BaseModel)` with `parts: dict[str, Asset]`
  - `STAGES` gains `"models"` after `"scene"`; edges become `scene → models → cad`
  - `fitted_scene(scene: Scene, assets: SceneAssets | None) -> Scene` in `nodes/models.py`
  - TS: `Asset`, `SceneAssets`, `Project.models?: SceneAssets`, `STAGES` + label `'3D models'`

- [ ] **Step 1: Write failing tests**
  - `test_stage_order_has_models_between_scene_and_cad`
  - `test_fitted_scene_replaces_size_with_bbox_only_for_resolved_parts`: parts with `glb_url=None` keep `size_mm`
  - `test_old_project_without_models_output_loads`
  - `test_scene_part_accepts_cad_hint`
- [ ] **Step 2: Run them**
  - Run: `uv run pytest tests/test_models_stage.py -v`
  - Expected: FAIL (import errors)
- [ ] **Step 3: Implement** the models, the graph edge, the stub node and `fitted_scene`.
  - `nodes/cad.py` builds its brief and template from `fitted_scene(scene, project.models)`.
  - Scene prompt text: one paragraph explaining `cad` hints, with the catalog key list injected through `{catalog_keys}`. Pass an empty string until Task 3.
  - Add `cad` hints to the `scene.json` fixture:
    - `catalog_key: "esp32_devkitc_v4"` on the board
    - `kicad: "LED_THT/LED_D5.0mm"` on the LED, if one exists
    - `catalog_key: "pump_mini_dc"` on the pump
- [ ] **Step 4: Run the full backend suite**
  - Run: `uv run pytest -q`
  - Expected: all pass, including the existing 101
- [ ] **Step 5: Commit** `feat(models): add models stage skeleton, CadHint and Asset`

### Task 2: STEP→GLB converter + cache

**Files:**
- Create: `backend/forge/partlib/__init__.py`, `backend/forge/partlib/cache.py`, `backend/forge/partlib/convert.py`, `backend/forge/partlib/_convert_worker.py`
- Test: `backend/tests/test_partlib_convert.py` (generate a STEP in the test with build123d: a 20×10×5 box plus a cylinder, coloured)

**Interfaces:**
- Produces:
  - `PartlibCache(root: Path)` with:
    - `.raw(tier, key) -> Path`
    - `.glb(tier, key) -> Path`
    - `.meta(tier, key) -> Path`
    - `.url(tier, key) -> str` (`/partlib/glb/<tier>/<key>.glb`)
    - `.write_atomic(path, data: bytes)`
  - `ConvertResult(BaseModel)` with `bbox_mm: list[float]`, `triangles: int`, `warnings: list[str]`
  - `async convert_step(src: Path, dst: Path, rotate_deg: list[float] = [0,0,0], timeout_s: float = 90) -> ConvertResult`. Runs `_convert_worker.py` in a subprocess and parses JSON stdout. Raises `ConvertError` on timeout or non-zero exit (the process is killed on cancel, the same pattern as `cad/runner.py`).
  - `def convert_shape_to_glb(shape, dst: Path, rotate_deg) -> ConvertResult`, the in-process core, reused by Task 6

- [ ] **Step 1: Write failing tests**
  - `test_box_converts_to_glb_with_bbox_in_scene_frame`: a CAD box 20×10×5 (x, y, z) gives `bbox_mm ≈ [20, 5, 10]` (W, H, D), centre ≈ 0 (read the GLB back with trimesh, or parse its accessors' min/max)
  - `test_colours_survive`: the GLB has ≥ 2 materials
  - `test_rotate_deg_applied`
  - `test_triangle_budget_coarsens`: monkeypatch the budget to 50 and assert a warning
  - `test_timeout_raises_convert_error`: worker cmd monkeypatched to `sleep`
  - `test_atomic_write_never_leaves_partial_file`
- [ ] **Step 2: Run** `uv run pytest tests/test_partlib_convert.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement**
  - Worker: `STEPCAFControl_Reader` with colour and name mode on, then `BRepMesh_IncrementalMesh` on each root shape, then the transform (rotate_deg, then the axis map, then recentre).
  - Write with `RWGltf_CafWriter(dst, binary=True)`.
  - The worker prints `{"bbox_mm", "triangles", "warnings"}`.
  - If trimesh is not already a dependency, add it as a test-only dev dependency.
- [ ] **Step 4: Run** the tests. Expected: PASS.
- [ ] **Step 5: Commit** `feat(partlib): STEP to GLB converter with cache`

### Task 3: Catalog + KiCad index + matcher

**Files:**
- Create:
  - `backend/forge/partlib/catalog.py`
  - `backend/forge/partlib/catalog.json` (seed: only entries verified in Task 7; ship it with the 3 fixture keys first)
  - `backend/forge/partlib/kicad_index.py`
  - `backend/forge/partlib/kicad_index.json.gz` (Task 3 ships a small hand-made index; Task 7 generates the real one)
  - `backend/forge/partlib/match.py`
- Test: `backend/tests/test_partlib_match.py`

**Interfaces:**
- Produces:
  - `CatalogEntry(BaseModel)` with `key: str`, `tier: Literal["vendor", "library"]`, `title: str`, `aliases: list[str]`, `mpns: list[str]`, `source_url: str | None`, `license: str`, `attribution: str`, `rotate_deg: list[float] = [0,0,0]`, `size_mm: list[float]` (nominal, for the sanity check), `models: list[str] = []` (v2 `PartModel` keys it can stand in for)
  - `load_catalog() -> list[CatalogEntry]`, cached
  - `catalog_prompt_keys() -> str` (one line per key: `key — title`)
  - `KicadIndex.load() -> KicadIndex` with `.exists(lib, name) -> bool` and `.closest(lib, name, cutoff=0.85) -> str | None`
  - `kicad_raw_url(lib, name) -> str` = `https://gitlab.com/kicad/libraries/kicad-packages3D/-/raw/master/{lib}.3dshapes/{name}.step`
  - `local_kicad_dir() -> Path | None`: checks `KICAD*_3DMODEL_DIR` env vars, then `C:/Program Files/KiCad/*/share/kicad/3dmodels`
  - `norm(s) -> str`: lower-case alphanumerics
  - `Candidate(BaseModel)` with `tier`, `key`, `source: Literal["user", "url", "local", "script"]`, `location: str`, `entry: CatalogEntry | None`
  - `candidates(part: ScenePart, user_dir: Path) -> list[Candidate]`: ordered by the spec's resolver order (user → catalog → kicad → library). Context props skip user, catalog-vendor and kicad.

- [ ] **Step 1: Write failing tests**
  - `test_user_dropin_wins_case_insensitive`
  - `test_catalog_by_key_then_by_mpn_alias`
  - `test_unknown_license_entry_skipped`
  - `test_kicad_exact_then_closest_same_lib_only`
  - `test_kicad_typo_below_cutoff_falls_through_no_raise`
  - `test_context_prop_goes_to_library_tier`
  - `test_library_by_v2_model_key`
  - `test_prompt_keys_lists_every_entry`
- [ ] **Step 2: Run them.** Expected: FAIL.
- [ ] **Step 3: Implement.** Wire `catalog_prompt_keys()` into the Task 1 scene prompt placeholder.
- [ ] **Step 4: Run them.** Expected: PASS.
- [ ] **Step 5: Commit** `feat(partlib): catalog, KiCad index and candidate matching`

### Task 4: Resolver + `models` node

**Files:**
- Create: `backend/forge/partlib/fetch.py`, `backend/forge/partlib/resolve.py`
- Modify: `backend/forge/nodes/models.py` (replace the stub)
- Test: `backend/tests/test_partlib_resolve.py`

**Interfaces:**
- Consumes: Task 2 `convert_step`, `PartlibCache`; Task 3 `candidates`, `kicad_raw_url`
- Produces:
  - `Fetcher` Protocol: `async get(url) -> bytes`
  - `HttpFetcher(max_bytes=40_000_000, timeout_s=30)`: streams and aborts over the cap with `FetchError`
  - `async resolve_part(part, cache, fetcher) -> Asset`: walks the candidates
    - cache hit = meta + glb exist, no work
    - else get bytes (user/local file, url fetch, or a script → Task 6 hook `build_library_model(key, dst)`), convert, size-sanity check, write meta
    - first success returns
    - every miss appends to `note`; ends in procedural
  - `async resolve_scene(scene, cache, fetcher, concurrency=3) -> SceneAssets`: dedupes by (tier, key) so each model converts once per run
  - `nodes/models.run` logs one line per part: `"<label>: <tier> <key>"` or `"procedural (<note>)"`, plus a summary `"n real / m library / k procedural"`

- [ ] **Step 1: Write failing tests** with a `FakeFetcher` serving the Task 2 test STEP:
  - `test_resolves_kicad_hint_and_sets_glb_url`
  - `test_second_resolve_is_cache_hit_no_fetch_no_convert`
  - `test_two_parts_same_model_convert_once`
  - `test_fetch_error_falls_to_next_tier_with_note`
  - `test_size_ratio_over_3_rejected`
  - `test_oversize_download_rejected`
  - `test_node_never_raises_on_total_failure`
- [ ] **Step 2: Run them.** Expected: FAIL.
- [ ] **Step 3: Implement.** In `FORGE_MOCK=1`, the node uses a `Fetcher` that reads `backend/tests/data/partlib/*.step` if present and otherwise fails. Demo mode stays offline.
- [ ] **Step 4: Run** the resolver tests, then the full backend suite. Expected: PASS.
- [ ] **Step 5: Commit** `feat(models): resolve scene parts to real CAD with tiered fallback`

### Task 5: API: static mount, re-resolve endpoint, credits

**Files:**
- Modify: `backend/forge/app.py`, `backend/forge/runner.py` (only if stage bookkeeping needs it)
- Create: `backend/forge/partlib/cli.py` and a `pyproject.toml` script entry `forge-partlib`
- Test: `backend/tests/test_partlib_api.py`

**Interfaces:**
- Produces:
  - `GET /partlib/...` static from the cache root
  - `POST /api/projects/{id}/models` → 202 and re-runs only the `models` stage (409 while the project is running), emitting the normal stage SSE events
  - `forge-partlib` subcommands:
    - `index` regenerates `kicad_index.json.gz` from the GitLab tree API (`/api/v4/projects/kicad%2Flibraries%2Fkicad-packages3D/repository/tree?recursive=true&per_page=100`, paginated, `.step` only)
    - `prefetch [--all]` converts every catalog entry
    - `add <file.step> --key K` copies the file into `user/`
    - `credits` writes `ATTRIBUTION.md`

- [ ] **Step 1: Write failing tests**
  - `test_partlib_static_serves_glb`
  - `test_rerun_models_endpoint_updates_assets_and_emits_events`
  - `test_rerun_models_409_while_running`
  - `test_offline_run_finishes_all_procedural`: Fetcher always raises; stage status `done`, log contains `procedural`
  - `test_cli_add_copies_to_user_dir`
- [ ] **Step 2: Run them.** Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** the full backend suite. Expected: PASS.
- [ ] **Step 5: Commit** `feat(partlib): serve models, re-resolve endpoint, CLI`

### Task 6: B-tier hobby library (own build123d models)

**Files:**
- Create:
  - `backend/forge/partlib/library/__init__.py`: `build_library_model(key: str, dst: Path) -> ConvertResult` dispatches to `<key>.build() -> Compound` (coloured), then calls `convert_shape_to_glb`
  - one module per key: `esp32_devkitc_v4`, `arduino_uno_r3`, `arduino_nano`, `breadboard_half`, `breadboard_full`, `servo_sg90`, `stepper_28byj48`, `driver_uln2003`, `ultrasonic_hcsr04`, `relay_module_1ch`, `soil_capacitive_v12`, `pump_mini_dc`, `dht22`, `oled_096_i2c`, `epaper_29_module`, `tp4056_board`, `buck_lm2596`, `cell_18650`, `battery_9v`, `plant_pot`, `water_tank`
  - library entries in `catalog.json` (`tier: "library"`, `license: "MIT (The Forge)"`, nominal `size_mm` from datasheets, `models` = matching v2 keys)
- Test: `backend/tests/test_partlib_library.py`

- [ ] **Step 1: Write failing tests**
  - `test_every_library_entry_builds_and_matches_nominal_size_within_5pct` (parametrized over the catalog library entries)
  - `test_every_v2_partmodel_key_with_a_library_twin_is_mapped`
- [ ] **Step 2: Run them.** Expected: FAIL.
- [ ] **Step 3: Implement** each model to its datasheet outline: board/PCB, major ICs/modules, headers, connectors, mounting holes and colours. It must be recognisable, not exhaustive.
- [ ] **Step 4: Run them.** Expected: PASS.
- [ ] **Step 5: Commit** `feat(partlib): own build123d hobby part library`

### Task 7: Curation: vendor catalog + real KiCad index (Opus task)

**Files:**
- Modify: `backend/forge/partlib/catalog.json`, `backend/forge/partlib/kicad_index.json.gz`

- [ ] **Step 1:** Run `uv run forge-partlib index` and commit the generated index. This is network work, done by a person or agent rather than in a test.
- [ ] **Step 2:** For each vendor candidate, open the source, confirm that the file downloads without an account, and read the repo LICENSE. Only verified entries go in, with `source_url`, `license` and `attribution`. Candidates:
  - Espressif `kicad-libraries`: WROOM/WROVER modules, plus DevKitC if present
  - Adafruit `Adafruit_CAD_Parts`: Feather ESP32/RP2040, QT Py, 128×64 OLED, NeoPixel ring, BME280, MAX98357, e-ink FeatherWing
  - Raspberry Pi: Pico/Pico W, Pi Zero 2 W, Pi 4/5
  - SparkFun: if their repos hold STEP files
- [ ] **Step 3:** Run `uv run forge-partlib prefetch --all`, then open `/?gallery` (Task 8). Fix `rotate_deg` per entry until the board lies flat with the components side up (+Y) and the USB facing the +Z or −X edge as in the photo.
- [ ] **Step 4:** Add KiCad aliases to the scene prompt's few-shot example. Families: `LED_THT`, `Resistor_THT`, `Capacitor_THT`, `Package_TO_SOT_THT`, `Package_DIP`, `Connector_PinHeader_2.54mm`, `Button_Switch_THT`, `TerminalBlock`, `Connector_USB`, `Connector_BarrelJack`, `Connector_JST`, `Relay_THT`, `Buzzer_Beeper`, `Potentiometer_THT`, `Crystal`, `Battery`.
- [ ] **Step 5: Commit** `data(partlib): curated vendor catalog and KiCad index`

### Task 8: Frontend: CadModel, source badges, re-resolve, gallery

**Files:**
- Create:
  - `frontend/src/three/CadModel.tsx`
  - `frontend/src/three/cadMaterials.ts` (+ `cadMaterials.test.ts`)
  - `frontend/src/hud/ModelGallery.tsx`
- Modify: `frontend/src/three/PartMesh.tsx`, `frontend/src/store.ts`, `frontend/src/api.ts`, `frontend/src/hud/PartsTab.tsx` (or wherever the PARTS list lives), `frontend/src/main.tsx` (gallery route on `?gallery`), `frontend/src/sampleProject.ts`

**Interfaces:**
- Consumes: `Project.models?.parts[id]: Asset`
- Produces:
  - `<CadModel url mode selected dim hot />`
  - `realifyMaterial(m: Material) -> Material`: clamps roughness to [0.35, 0.9] and metalness to [0, 0.8], and recognises KiCad's pin/metal colours
  - `holoize(scene: Object3D, mat) -> Object3D`: clones and swaps materials
  - `api.rerunModels(id)`

- [ ] **Step 1: Write failing tests**
  - `realifyMaterial clamps and keeps colour`
  - `holoize replaces every mesh material and does not mutate the cached scene`
  - `PartMesh picks CadModel only when glb_url set` (test the selector function `modelSourceFor(part, assets)`)
  - `api.rerunModels posts to /models`
- [ ] **Step 2: Run** `npx vitest run`. Expected: FAIL.
- [ ] **Step 3: Implement.**
  - Wrap `CadModel` in `<Suspense fallback={<Model …/>}>`.
  - Hologram mode: holo material with the existing edge overlay. Realistic mode: castShadow / receiveShadow.
  - The hit box uses `asset.bbox_mm`.
  - Badge colours: KiCad blue, vendor green, library amber, procedural grey.
  - Gallery: grid of all catalog entries from `GET /api/partlib/catalog` (add this read-only route in this task). Each tile shows the model, its bbox wireframe, the nominal-size box and RGB axes.
- [ ] **Step 4: Run** `npx vitest run`, `npx tsc -b` and `npm run build`. Expected: all pass, tsc clean.
- [ ] **Step 5: Commit** `feat(ui): render real CAD models with source badges and gallery`

### Task 9: Verification

- [ ] **Step 1:** In demo mode with test STEP data, open the plant waterer:
  - the board, pump and LED are real models in both render modes
  - the case fits them, with no part poking through the walls when assembled
  - the exploded view is unchanged
  - screenshot both modes
- [ ] **Step 2:** Run `forge-partlib prefetch` for the catalog, then press ⟳ MODELS on the user's existing plant and Tamagotchi projects. They upgrade with no LLM cost (the log shows $0).
- [ ] **Step 3:** Pull the network (set `HTTPS_PROXY` to a dead port) and re-resolve. Everything falls back and nothing hangs.
- [ ] **Step 4:** Full suites: `uv run pytest -q`, `npx vitest run`, `npx tsc -b`. Then update the memory note, commit and push.
- [ ] **Step 5:** Ask the user before any live end-to-end run (~$1–3).

## Order and parallelism

1. Task 1 first.
2. Tasks 2 and 3 in parallel.
3. Then Task 4, then Task 5.
4. Task 6 can run in parallel with 4 and 5: it only needs Task 2's `convert_shape_to_glb`.
5. Task 7 needs Tasks 5 and 8 (CLI and gallery).
6. Task 8 needs only the Task 1 types and can start once Task 1 lands.
7. Task 9 last.

Model split: Sonnet implements Tasks 1–6 and 8. Opus does the Task 7 curation (licence judgement, orientation) and the reviews.
