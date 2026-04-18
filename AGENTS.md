# AGENTS

This repository is an agent-first CAD workspace. Most agents working here should be doing CAD work, not app-platform work.

The product in this repo is a live CadQuery loop:

- author Python CAD
- rebuild automatically
- render in the browser

## Purpose

Use this repo to generate or revise CAD geometry through code. The default operating mode is:

1. edit the model script
2. let the backend rebuild the model
3. inspect the live preview
4. iterate until the geometry is correct

If the user asks for a bracket, enclosure, mounting plate, keepout, fixture, adapter, or similar part, the first place to work is the CAD script, not the frontend.

## Repo Map

- `backend/models/current.py`: primary CAD script; this is the main file most agents should edit
- `backend/app/build_manager.py`: executes the CAD script, exports geometry, and broadcasts state updates
- `backend/app/main.py`: FastAPI entrypoint for the API and WebSocket
- `backend/generated/`: generated preview artifacts; do not hand-edit
- `frontend/src/main.ts`: browser UI shell and state wiring
- `frontend/src/editor.ts`: CodeMirror editor
- `frontend/src/viewer.ts`: Three.js preview viewer
- `scripts/dev.py`: one-command local dev runner

## How It Works

The loop is:

1. the user or an agent edits `backend/models/current.py`
2. the backend writes the file and runs it in a controlled namespace
3. the script must expose geometry via one of:
   - `result = ...`
   - `build()` returning the model
   - `show_object(...)`
4. if the result is a CadQuery `Assembly`, the backend exports `GLB`
5. otherwise the backend exports `STL`
6. the frontend receives a WebSocket update and reloads the preview

This means agents should think in terms of "return one top-level model for preview".

## Default Agent Workflow

For most CAD tasks:

1. edit `backend/models/current.py`
2. parameterize key dimensions near the top of the file
3. model with CadQuery primitives and selectors
4. keep reference geometry and actual printable/manufacturable geometry distinct
5. verify the preview updates and the model rebuilds without errors

Only edit backend/frontend infrastructure when the task is about the tool itself rather than the CAD model.

## Modeling Rules For Agents

- Prefer explicit named parameters over magic numbers.
- Preserve obvious datums and origins. Centering everything arbitrarily makes downstream mating harder.
- If the part has a "mounting face" or "ground plane", model around that intentionally.
- Use `Assembly` when the user is reasoning about multiple parts together.
- Keep scripts readable; a future agent should be able to continue the model without reverse-engineering it.
- Add brief comments only where the modeling intent is not obvious from the code.

## Reference Parts And Imported Geometry

Imported geometry is allowed and expected.

Use:

- `STEP` for 3D reference parts and purchased components
- `DXF` for 2D outlines and hole patterns

CadQuery officially supports importing `STEP` and `DXF`. Imported geometry is not parametric design history, so agents should treat it as reference geometry, not editable source.

Recommended practice:

- keep vendor parts immutable
- use imported parts for visualization and interference checking
- create simplified keepouts, hole patterns, and mating envelopes in native CadQuery
- use datasheets/mechanical drawings as the dimensional source of truth

If you add reference parts, prefer a structure like:

- `vendor/parts/<vendor-or-family>/<part-name>.step`
- `vendor/parts/<vendor-or-family>/README.md`

The README should note where the model came from and what it is trusted for, such as:

- full mechanical reference
- connector shell only
- approximate envelope only

## Engineering Expectations

This repo is for good engineering, not throwaway shape generation.

Agents should:

- expose critical fit dimensions as parameters
- avoid hard-coding offsets that should be derived from known dimensions
- model mounting holes, board standoffs, clearances, and connector access intentionally
- distinguish between nominal geometry and clearance geometry
- prefer simple, robust solids over fragile chains when either would satisfy the requirement

If fit is important, it is usually better to model:

- the real part
- the keepout
- the mating part

rather than only the final printable shell.

## Current Tool Limits

Be aware of the current system boundaries:

- preview is mesh-based in the browser
- there is no full parametric feature tree UI
- there is no persistent project database
- there is no automatic units/part-library management yet
- there is no assembly editor beyond what CadQuery scripting provides

So agents should optimize for correct scripted geometry and a clean edit-rebuild-preview loop.

## Running The App

From the repo root:

```bash
npm run dev
```

This starts:

- backend API on `http://127.0.0.1:8000`
- frontend UI on `http://127.0.0.1:5173`

## When In Doubt

If the user asks for CAD, do CAD.

Start with `backend/models/current.py`, keep the model parameterized, and use the preview loop to iterate quickly. Touch the viewer or backend only if the user is explicitly asking to improve the tool itself.
