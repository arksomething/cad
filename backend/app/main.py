from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel
import uvicorn

from backend.app.build_manager import BuildManager


ROOT = Path(__file__).resolve().parents[2]
manager = BuildManager(ROOT)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    await manager.startup()
    try:
        yield
    finally:
        await manager.shutdown()


app = FastAPI(title="Agent CAD API", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ScriptUpdate(BaseModel):
    script: str


@app.get("/api/state")
async def state() -> dict:
    return await manager.get_state()


@app.post("/api/script")
async def update_script(payload: ScriptUpdate) -> dict:
    return await manager.update_script(payload.script)


@app.post("/api/reload")
async def reload_workspace() -> dict:
    return await manager.reload()


@app.get("/api/model")
async def model() -> FileResponse:
    path = await manager.get_model_path()
    if path is None or not path.exists():
        raise HTTPException(status_code=404, detail="No model has been rendered yet.")

    media_type = "model/gltf-binary" if path.suffix == ".glb" else "model/stl"
    return FileResponse(path, media_type=media_type, filename=path.name)


@app.get("/api/export/{export_key}")
async def export_model(export_key: str) -> FileResponse:
    path = await manager.get_export_path(export_key)
    if path is None or not path.exists():
        raise HTTPException(status_code=404, detail=f"Export `{export_key}` is not available for the current model.")

    media_types = {
        ".glb": "model/gltf-binary",
        ".step": "model/step",
        ".stp": "model/step",
        ".stl": "model/stl",
    }
    media_type = media_types.get(path.suffix, "application/octet-stream")
    return FileResponse(path, media_type=media_type, filename=path.name)


@app.websocket("/ws")
async def websocket_updates(websocket: WebSocket) -> None:
    await websocket.accept()
    queue = await manager.subscribe()
    try:
        while True:
            payload = await queue.get()
            await websocket.send_text(payload)
    except (WebSocketDisconnect, RuntimeError):
        manager.unsubscribe(queue)


def run() -> None:
    uvicorn.run("backend.app.main:app", host="127.0.0.1", port=8000, reload=False)


if __name__ == "__main__":
    run()
