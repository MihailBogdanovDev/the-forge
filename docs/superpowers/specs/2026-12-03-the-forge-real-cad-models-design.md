# The Forge — Real CAD part models (v3) — Design

Status: approved direction (user, 2026-12-03): "option C, real CAD files from manufacturers, as much as possible for free; B as fallback for common hobby parts missing from C." Plan only; not built yet.

## Why

The 3D view should show the build the way it will really look. v2 draws ~38 part types in code (option A). They read as "a green board" or "a motor can", not as *this* ESP32 DevKit or *this* SG90. The user wants exact geometry from manufacturers where it exists, a curated set of real models for common hobby modules where it doesn't, and the existing procedural models only as the final fallback.

## Goals

- Every scene part resolves to the best free model through one fallback chain:
  1. **User drop-in**: a STEP the user downloaded themselves (SnapMagic, a manufacturer site) into `data/partlib/user/`.
  2. **Vendor CAD (C)**: official STEP files from free public repos, with no account needed (Espressif, Adafruit, Raspberry Pi and similar), listed in a curated catalog.
  3. **KiCad library (C)**: `kicad-packages3D` STEP models for discrete parts: LEDs, resistors, capacitors, TO-220/TO-92, DIP ICs, headers, buttons, switches, terminal blocks, USB/barrel/JST connectors, relays, buzzers, potentiometers, crystals, battery holders.
  4. **Hobby library (B)**: our own build123d models of generic hobby modules with no free official CAD (generic ESP32 DevKitC clone, Uno/Nano if no free official file, breadboards, SG90, 28BYJ-48 + ULN2003, HC-SR04, relay module, capacitive soil sensor, mini pump, DHT22, 0.96" OLED, 2.9" e-paper module, TP4056, LM2596/MT3608, 18650 cell, 9 V battery).
  5. **Procedural (A)**: today's `three/models/*`, unchanged.
- **Free:** no paid APIs, no accounts, no extra LLM calls. Matching is deterministic code. The scene prompt only gains a hint field.
- The case is designed around the real model sizes, since the enclosure must fit what you actually buy.
- Works offline after first use: downloads are cached and converted once, then reused across projects.
- Hologram mode still looks like a hologram: real geometry, holo material.
- Every model shows its source and licence (credits in the PARTS tab).

## Non-goals

- Logging into SnapMagic, Ultra Librarian, GrabCAD or Octopart, or scraping them. The user drop-in folder covers account-gated files.
- AI image-to-3D (option D).
- Matching pins to the real model's pins. Wires keep their LLM pin offsets.
- Committing third-party CAD binaries to the repo. Only the catalog, the KiCad name index and our own B-tier source scripts are committed.

## Anti-goals

- A pipeline run must never fail or stall because of models. Any miss, timeout or conversion error drops to the next tier with a log line.
- No silent licence surprises. A catalog entry without a known licence is never used.
- No wrong-size models. If a resolved model's bounding box is wildly off from the planned size (any axis ratio > 3× after orientation), reject it and fall through. A wrong exact model is worse than a right generic one.

## Approaches considered

| | Approach | Trade-off |
|---|---|---|
| **1 (chosen)** | Deterministic resolver stage after `scene`. Curated catalog, KiCad name index, B-tier scripts. STEP→GLB through OCP's XCAF reader and glTF writer (colours kept), cached in the data dir. | One-time curation work. Free, offline-capable, predictable. |
| 2 | Have the LLM search the web for STEP files per project. | Costs tokens on every run, often lands on account-gated pages, and licences are unclear. Rejected. |
| 3 | Clone all of `kicad-packages3D` locally. | Several GB, mostly unused. Rejected for per-file on-demand fetch. A local KiCad install is used if one is present. |

## Design

### Stage and data flow

The graph becomes `scene → models → cad` (`models` = new stage, label "3D models"). It is deterministic and costs $0.

- **Output** `SceneAssets { parts: {part_id: Asset} }` is stored as the project's `models` stage output. The scene itself is not mutated, so retry semantics stay simple.
- **`Asset`**:
  - `tier`: user | vendor | kicad | library | procedural
  - `key`
  - `glb_url | None`
  - `source_url`
  - `license`
  - `attribution`
  - `bbox_mm` [W,H,D], in the scene frame after orientation
  - `note`, which records why higher tiers missed
- **`fitted_scene(scene, assets)`**: copies the scene with each resolved part's `size_mm` replaced by `bbox_mm`. The CAD stage and its template fallback use it, so the case fits the real parts. `validate_scene` runs again on the fitted scene; overlaps produce warnings only.
- **Scene prompt**: gains an optional per-part `cad` hint:
  - `mpn`: manufacturer part number, if known
  - `catalog_key`: chosen from the catalog key list placed in the prompt
  - `kicad`: `"Library/ModelName"`, e.g. `"LED_THT/LED_D5.0mm"`
  The LLM already knows KiCad naming. The resolver validates every hint and never trusts it blindly.
- **Re-resolve endpoint**: `POST /api/projects/{id}/models`. It is free and upgrades old projects and existing projects after the catalog grows. A UI button "⟳ MODELS" sits in the PARTS tab.

### Resolver order (per part, first hit wins)

1. User drop-in: `user/<mpn or catalog_key>.step` (case-insensitive).
2. Catalog entry via `catalog_key`, or alias/MPN match (normalised: lower-case, alphanumerics only).
3. KiCad: the `kicad` hint, exact against the shipped name index, else closest name by `difflib` (cutoff 0.85) within the same library.
4. B library via `catalog_key` or the part's v2 `model` key, using a mapping table, e.g. `servo_micro → sg90`.
5. Procedural, which is the existing behaviour: `glb_url=None`.
6. `is_context` props (pots, tanks) skip 1–3 and go straight to B, then A.

### Sources (verified per entry at curation time)

- **KiCad `kicad-packages3D`** (gitlab.com/kicad/libraries).
  - Licence: CC-BY-SA 4.0 with the use exception.
  - Fetched per file from the raw URL into the user's local cache and never redistributed.
  - A shipped `kicad_index.json.gz` lists library/model names, generated by a CLI command from the GitLab tree API.
  - Uses the local KiCad 3D model dir if KiCad is installed.
- **Espressif `kicad-libraries`** (GitHub): modules and some dev boards. Licence checked per file.
- **Adafruit `Adafruit_CAD_Parts`** (GitHub): STEP for Adafruit boards. Listed as MIT; confirm against the repo LICENSE before use.
- **Raspberry Pi**: official STEP files for Pico and Pi boards, if publicly downloadable without an account.
- Anything that needs an account goes in the user drop-in folder, not the catalog.

### Conversion

- Runs in a subprocess with a 90 s timeout, the same pattern as the CAD runner.
- Steps: `STEPCAFControl_Reader` (colours and names) → mesh (`BRepMesh_IncrementalMesh`, linear deflection 0.05 mm, angular 0.3 rad) → `RWGltf_CafWriter` → `.glb`.
- Then orient: apply the catalog `rotate_deg`, then the CAD→scene axis map (x, y, z) → (x, z, −y), and recentre on the bbox centre.
- Triangle budget is 150k per model. If over, re-mesh coarser: deflection ×4, up to two times. If still over, keep it with a warning.
- Download cap is 40 MB per file, with an httpx timeout of 30 s.
- Cache layout:
  - `data/partlib/raw/<tier>/<key>.step`
  - `data/partlib/glb/<tier>/<key>.glb`
  - `data/partlib/meta/<tier>/<key>.json`, holding the bbox, triangle count and source
- The B tier generates its GLBs from `forge/partlib/library/<key>.py` build123d scripts on first use, through the same writer.
- Served at `/partlib/...` (static mount).

### Frontend

- A new `CadModel` component: `useGLTF(asset.glb_url)` inside `<Suspense fallback={procedural Model}>`, scaled `MM`, already centred.
- In hologram mode it clones the scene and swaps every mesh material for the holo material, with the edges overlay on.
- In realistic mode it keeps the file's colours, lifted through `materialFor` normalisation (roughness and metalness clamps) so KiCad's flat colours look right under studio light, and casts shadows.
- `PartMesh` uses `CadModel` when `assets[part.id]?.glb_url`, otherwise today's path. The hit box uses the asset's bbox.
- The PARTS tab shows a source badge per item (KiCad / Adafruit / Espressif / Library / Procedural), plus a credits list and the "⟳ MODELS" button.
- A dev gallery at `/?gallery` shows every catalog and library model next to its bbox, the orientation axes and the planned-size box. It is used to curate orientation once by eye.

### Licences and attribution

Each catalog entry carries `license` and `attribution`. The resolver skips entries where the licence is missing or `unknown`. Credits are shown in the UI. `data/partlib/ATTRIBUTION.md` is regenerated from the cache.

## Left to the builder

- Exact deflection and triangle values within the stated budget.
- Gallery styling.
- Which extra KiCad libraries go into the index beyond the listed families (the index can contain all; size is a few hundred KB gzipped).

## Open questions for later

- Should the B tier also accept CC-BY community models from Printables with attribution? Default is no: own scripts only.
- Should finished conversions be pre-warmed with a `prefetch` CLI for the catalog's common set? The CLI exists; when to run it is the user's call.
