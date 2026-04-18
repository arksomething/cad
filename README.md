# Agent CAD

Minimal agent-first CAD scaffold built around CadQuery.

What this gives you:

- A single authoritative script at `backend/models/current.py`
- A Python API that rebuilds the model whenever that script changes
- A browser UI with a Python editor and live 3D preview
- `STL` preview for single solids and `GLB` preview for CadQuery assemblies

## Why this stack

- `uv` manages the Python environment and lockfile cleanly
- `CadQuery` is the geometry engine
- `FastAPI` provides the API and WebSocket update channel
- `Vite` + `TypeScript` + `Three.js` provide a maintainable local viewer

This is the right complexity for a serious prototype. It is not yet a full CAD application with constraints, persistence, collaboration, or robust assembly editing, but it gives you the core script-to-render loop cleanly.

## Run it

Install backend dependencies:

```bash
uv sync
```

Install frontend dependencies:

```bash
cd frontend
npm install
```

Or install everything from the repo root:

```bash
npm install
npm run install:all
```

Start the backend:

```bash
uv run agent-cad-api
```

Start the frontend:

```bash
cd frontend
npm run dev
```

Open `http://127.0.0.1:5173`.

## One-command development

From the repo root:

```bash
npm run dev
```

This starts both the backend API and the frontend dev server and shuts both down together when you exit.

## How the loop works

1. Edit `backend/models/current.py` in the browser or in your own editor.
2. The backend recompiles it on change.
3. If the script returns a solid or workplane, the backend exports `STL`.
4. If the script returns a CadQuery assembly, the backend exports `GLB`.
5. The frontend receives a WebSocket update and reloads the model.

## Script contract

Your script can expose the model in one of three ways:

- Define `result`
- Define `build()` and return the model
- Call `show_object(...)`

Example:

```python
import cadquery as cq

result = (
    cq.Workplane("XY")
    .box(80, 60, 10)
    .faces(">Z")
    .workplane()
    .hole(22)
)
```
