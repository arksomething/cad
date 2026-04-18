from __future__ import annotations

import asyncio
import json
import os
import sys
import traceback
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import cadquery as cq
from watchfiles import awatch


DEFAULT_SCRIPT = """import cadquery as cq

plate_length = 90
plate_width = 60
plate_thickness = 8
mount_spacing_x = 70
mount_spacing_y = 40
mount_hole_diameter = 4
center_hole_diameter = 20

result = (
    cq.Workplane("XY")
    .box(plate_length, plate_width, plate_thickness)
    .faces(">Z")
    .workplane()
    .rect(mount_spacing_x, mount_spacing_y, forConstruction=True)
    .vertices()
    .hole(mount_hole_diameter)
    .faces(">Z")
    .workplane()
    .hole(center_hole_diameter)
    .edges("|Z")
    .fillet(2)
)
"""


@dataclass(slots=True)
class ExportOption:
    key: str = ""
    label: str = ""
    url: str = ""


@dataclass(slots=True)
class BuildState:
    status: str = "starting"
    version: int = 0
    error: str | None = None
    script: str = ""
    script_path: str = ""
    model_format: str | None = None
    model_url: str | None = None
    updated_at: str | None = None
    exports: list[ExportOption] = field(default_factory=list)


class BuildManager:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.script_path = self.root / "backend" / "models" / "current.py"
        self.generated_dir = self.root / "backend" / "generated"
        self.state = BuildState(script_path=str(self.script_path))
        self._lock = asyncio.Lock()
        self._subscribers: set[asyncio.Queue[str]] = set()
        self._watch_task: asyncio.Task[None] | None = None
        self._model_path: Path | None = None
        self._export_paths: dict[str, Path] = {}

    async def startup(self) -> None:
        self.generated_dir.mkdir(parents=True, exist_ok=True)
        self.script_path.parent.mkdir(parents=True, exist_ok=True)

        if not self.script_path.exists():
            self.script_path.write_text(DEFAULT_SCRIPT, encoding="utf-8")

        await self.rebuild()
        self._watch_task = asyncio.create_task(self._watch_loop(), name="cad-script-watch")

    async def shutdown(self) -> None:
        if self._watch_task is None:
            return

        self._watch_task.cancel()
        try:
            await self._watch_task
        except asyncio.CancelledError:
            pass

    async def get_state(self) -> dict[str, Any]:
        async with self._lock:
            return asdict(self.state)

    async def get_model_path(self) -> Path | None:
        async with self._lock:
            return self._model_path

    async def get_export_path(self, export_key: str) -> Path | None:
        async with self._lock:
            return self._export_paths.get(export_key)

    async def update_script(self, script: str) -> dict[str, Any]:
        self.script_path.write_text(script, encoding="utf-8")
        await self.rebuild()
        return await self.get_state()

    async def reload(self) -> dict[str, Any]:
        await self.rebuild()
        return await self.get_state()

    async def subscribe(self) -> asyncio.Queue[str]:
        queue: asyncio.Queue[str] = asyncio.Queue(maxsize=1)
        self._subscribers.add(queue)
        await queue.put(json.dumps(await self.get_state()))
        return queue

    def unsubscribe(self, queue: asyncio.Queue[str]) -> None:
        self._subscribers.discard(queue)

    async def rebuild(self) -> None:
        async with self._lock:
            script = self.script_path.read_text(encoding="utf-8")
            self.state.status = "building"
            self.state.error = None
            self.state.script = script

        await self._broadcast()

        try:
            model_path, model_format, export_paths = await asyncio.to_thread(self._build_sync, script)
        except Exception:
            error = traceback.format_exc()
            async with self._lock:
                self.state.status = "error"
                self.state.error = error
                self.state.updated_at = self._timestamp()
            await self._broadcast()
            return

        async with self._lock:
            self._model_path = model_path
            self._export_paths = export_paths
            self.state.status = "ready"
            self.state.error = None
            self.state.version += 1
            self.state.model_format = model_format
            self.state.model_url = f"/api/model?v={self.state.version}"
            self.state.exports = self._make_exports(self.state.version, export_paths)
            self.state.updated_at = self._timestamp()

        await self._broadcast()

    async def _watch_loop(self) -> None:
        watch_root = self.script_path.parent.resolve()
        async for changes in awatch(watch_root):
            changed_paths = {Path(path).resolve() for _, path in changes}
            if self.script_path.resolve() not in changed_paths:
                continue

            script = self.script_path.read_text(encoding="utf-8")
            async with self._lock:
                if script == self.state.script:
                    continue

            await self.rebuild()

    async def _broadcast(self) -> None:
        payload = json.dumps(await self.get_state())

        stale: list[asyncio.Queue[str]] = []
        for queue in self._subscribers:
            while not queue.empty():
                try:
                    queue.get_nowait()
                except asyncio.QueueEmpty:
                    break

            try:
                queue.put_nowait(payload)
            except asyncio.QueueFull:
                stale.append(queue)

        for queue in stale:
            self._subscribers.discard(queue)

    def _build_sync(self, script: str) -> tuple[Path, str, dict[str, Path]]:
        shown: list[Any] = []

        def show_object(obj: Any, *_args: Any, **_kwargs: Any) -> None:
            shown.append(obj)

        namespace: dict[str, Any] = {
            "__file__": str(self.script_path),
            "__name__": "__cadquery_live__",
            "cadquery": cq,
            "cq": cq,
            "show_object": show_object,
        }

        with self._script_environment():
            exec(compile(script, str(self.script_path), "exec"), namespace)

            model = namespace.get("result")
            if model is None and callable(namespace.get("build")):
                model = namespace["build"]()
            if model is None and shown:
                model = shown[-1]

        if model is None:
            raise ValueError("Script must define `result`, define `build()`, or call `show_object(...)`.")

        assembly_type = getattr(cq, "Assembly", None)
        if assembly_type is not None and isinstance(model, assembly_type):
            preview_final_path = self.generated_dir / "model.glb"
            step_final_path = self.generated_dir / "model.step"
            self._export_atomic(lambda path: model.export(str(path)), preview_final_path)
            self._export_atomic(lambda path: model.export(str(path)), step_final_path)
            self._cleanup_unused_outputs({"glb", "step"})
            return preview_final_path, "glb", {"glb": preview_final_path, "step": step_final_path}

        preview_final_path = self.generated_dir / "model.stl"
        step_final_path = self.generated_dir / "model.step"
        self._export_atomic(lambda path: cq.exporters.export(model, str(path)), preview_final_path)
        self._export_atomic(lambda path: cq.exporters.export(model, str(path)), step_final_path)
        self._cleanup_unused_outputs({"stl", "step"})
        return preview_final_path, "stl", {"stl": preview_final_path, "step": step_final_path}

    def _export_atomic(self, exporter, final_path: Path) -> None:
        next_path = final_path.with_suffix(f".next{final_path.suffix}")
        exporter(next_path)
        next_path.replace(final_path)

    def _cleanup_unused_outputs(self, keep_suffixes: set[str]) -> None:
        for suffix in ("stl", "glb", "step"):
            if suffix in keep_suffixes:
                continue

            candidate = self.generated_dir / f"model.{suffix}"
            next_candidate = self.generated_dir / f"model.next.{suffix}"
            if candidate.exists():
                candidate.unlink()
            if next_candidate.exists():
                next_candidate.unlink()

    def _make_exports(self, version: int, export_paths: dict[str, Path]) -> list[ExportOption]:
        order = ("step", "stl", "glb")
        labels = {
            "step": "Export STEP",
            "stl": "Download STL",
            "glb": "Download GLB",
        }

        exports: list[ExportOption] = []
        for key in order:
            if key not in export_paths:
                continue

            exports.append(ExportOption(key=key, label=labels[key], url=f"/api/export/{key}?v={version}"))

        return exports

    @contextmanager
    def _script_environment(self) -> Any:
        previous_cwd = Path.cwd()
        script_dir = self.script_path.parent
        script_dir_str = str(script_dir)

        sys.path.insert(0, script_dir_str)
        os.chdir(script_dir)
        try:
            yield
        finally:
            os.chdir(previous_cwd)
            if sys.path and sys.path[0] == script_dir_str:
                sys.path.pop(0)

    @staticmethod
    def _timestamp() -> str:
        return datetime.now(timezone.utc).isoformat()
