# The Forge

A personal workshop assistant for electronics builds. Describe what you want to build. A pipeline of
AI agents then researches it, designs it, finds parts and prices, judges how realistic it is, lists the
tools you need, writes a step-by-step build guide, and points you to learning material. All of it shows
up in a holographic 3D workspace (think Tony Stark's lab) with an exploded view and an AI-generated,
3D-printable enclosure.

![The Forge — assembled view](docs/screenshots/assembled.jpg)
![The Forge — exploded view](docs/screenshots/exploded.jpg)

> Status: proof of concept. See the [design spec](docs/superpowers/specs/2026-12-03-the-forge-design.md)
> and the [implementation plan](docs/superpowers/plans/2026-12-03-the-forge-poc.md).

## How it works

```
idea ─▶ intake ─▶ research ─▶ design ─┬─▶ source_parts ─┐
                                      ├─▶ learn ─────────┤
                                      ├─▶ scene ─────────┼─▶ assess ─▶ guide
                                      └─▶ cad ───────────┘
```

- **Backend:** Python, FastAPI, and LangGraph. Each stage is a Claude-powered specialist. The research
  stages use Claude's web search. The CAD stage writes a build123d script that runs in a sandbox and
  produces STL/GLB files.
- **Frontend:** React, react-three-fiber, a holographic shader and bloom, plus glass HUD panels.
- **Demo mode:** with no API key, the app serves a canned "smart plant watering station" project so
  you can explore the UI for free.

## Quick start

Requirements: [uv](https://docs.astral.sh/uv/) and Node 20+.

```bash
# backend
cd backend
uv sync --extra cad          # the cad extra adds build123d for printable parts
uv run uvicorn forge.app:app --port 8000

# frontend (second terminal)
cd frontend
npm install
npm run dev                  # http://localhost:5180
```

To use real AI, put your key in `backend/.env`:

```bash
cp backend/.env.example backend/.env    # Windows: copy backend\.env.example backend\.env
# then edit backend/.env:  ANTHROPIC_API_KEY=sk-ant-...
```

`backend/.env` is git-ignored. Variables already set in your shell win over the file. Without a key,
or with `FORGE_MOCK=1`, the app runs in demo mode.

| Env var | Meaning |
|---|---|
| `ANTHROPIC_API_KEY` | Enables live mode |
| `FORGE_MOCK=1` | Forces demo mode |
| `FORGE_MODEL_<STAGE>` | Per-stage model override, e.g. `FORGE_MODEL_DESIGN=claude-sonnet-5-5` (default `claude-opus-5-5`) |
| `FORGE_DATA_DIR` | Where projects are saved (default `backend/data`) |
| `FORGE_NO_DOTENV=1` | Skip loading `backend/.env` (the test suite sets this) |

## Tests

```bash
cd backend && uv run pytest -q
cd frontend && npx vitest run && npm run build
```
