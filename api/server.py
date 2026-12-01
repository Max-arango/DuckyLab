"""DuckyLab — servidor FastAPI para Vercel.

Serves el IDE estático en ``/`` y la API REST en ``/api``.
Esta versión está preparada para desplegarse en Vercel como Function.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from pydantic import BaseModel, Field

# Configurar path para importar el engine de Duckylab
# En Vercel, el directorio del proyecto es el root
_PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Añadir engine a path
_ENGINE_DIR = _PROJECT_ROOT / "engine"
if str(_ENGINE_DIR) not in sys.path:
    sys.path.insert(0, str(_ENGINE_DIR))

from duckylab_engine import (COMMANDS, LANGUAGE_VERSION, __version__,
                             known_layouts, validate_source)
from duckylab_engine.command_registry import command_index

# Importar módulos del proyecto (ahora como imports absolutos)
try:
    from providers import build_providers
    from runner import ExecutionManager
    from store import Store
except ImportError:
    # Fallback para Vercel: importar desde engine si es necesario
    from duckylab_engine import build_providers as _build_providers
    from duckylab_engine import ExecutionManager as _ExecutionManager
    from duckylab_engine import Store as _Store
    build_providers = _build_providers
    ExecutionManager = _ExecutionManager
    Store = _Store

app = FastAPI(title="DuckyLab API", version=__version__)

STORE = Store()
PROVIDERS = build_providers()
MANAGER = ExecutionManager(STORE, PROVIDERS)

FRONTEND = os.environ.get(
    "DUCKYLAB_FRONTEND",
    str(_PROJECT_ROOT.parent / "index.html"))

API_KEY = os.environ.get("DUCKYLAB_API_KEY", "").strip()
MAX_CODE_LENGTH = int(os.environ.get("DUCKYLAB_MAX_CODE", "20000"))
MAX_EXEC_SECONDS = float(os.environ.get("DUCKYLAB_MAX_EXEC_SECONDS", "300"))


async def require_key(request: Request):
    """Autenticación opcional por API key (para despliegues expuestos)."""
    if not API_KEY:
        return
    supplied = request.headers.get("X-API-Key", "")
    if supplied != API_KEY:
        raise HTTPException(status_code=401, detail="API key inválida")


# --- modelos ---

class ProjectIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str = ""
    code: str = Field(default="", max_length=MAX_CODE_LENGTH)
    target_os: str = "WINDOWS"
    layout: str = "en-us"


class ProjectPatch(BaseModel):
    name: str | None = None
    description: str | None = None
    code: str | None = Field(default=None, max_length=MAX_CODE_LENGTH)
    target_os: str | None = None
    layout: str | None = None
    save_version: bool = False
    message: str = ""


class ExecutionIn(BaseModel):
    code: str = Field(max_length=MAX_CODE_LENGTH)
    layout: str = "en-us"
    provider: str = "simulator"
    machine_id: str = "sim-windows"
    target_os: str = "WINDOWS"
    breakpoints: list[int] = []
    payload_name: str = "sin título"
    project_id: str | None = None
    options: dict = Field(default_factory=lambda: {"delay_scale": 0.5})


class ControlIn(BaseModel):
    action: str
    mode: str | None = "into"
    lines: list[int] | None = None


class ValidateIn(BaseModel):
    code: str = Field(max_length=MAX_CODE_LENGTH)


class VMActionIn(BaseModel):
    name: str = ""


# --- salud ---

@app.get("/api/health")
def health():
    return {"status": "ok", "engine": __version__,
            "language": LANGUAGE_VERSION}


@app.get("/api/audit")
def audit():
    """Auditoría de infraestructura del backend (honestidad primero)."""
    import sys
    qemu = PROVIDERS.get("qemu-kvm")
    mac = PROVIDERS.get("macos-apple")
    return {
        "python": sys.version.split()[0],
        "providers": {pid: {"available": p.availability().available,
                            "reason": p.availability().reason,
                            "injection_level": p.availability().injection_level}
                      for pid, p in PROVIDERS.items()},
        "kvm": {"dev_kvm": os.path.exists("/dev/kvm")},
        "notes": ("Este backend informa siempre la indisponibilidad con su "
                  "motivo exacto; nunca simula máquinas en ejecución."),
    }


@app.get("/api/providers")
def providers_list():
    return [{"id": pid, "label": p.label,
             "availability": p.availability().__dict__}
            for pid, p in PROVIDERS.items()]


@app.get("/api/vms")
def vms():
    out = []
    for pid, p in PROVIDERS.items():
        st = p.availability()
        out.append({"provider": pid, "available": st.available,
                    "reason": st.reason,
                    "injection_level": st.injection_level,
                    "machines": [m.__dict__ for m in p.list_machines()]})
    return out


@app.post("/api/vms/{provider_id}/{machine_id}/{action}")
def vm_action(provider_id: str, machine_id: str, action: str,
              body: VMActionIn | None = None):
    p = PROVIDERS.get(provider_id)
    if p is None:
        raise HTTPException(404, "proveedor desconocido")
    try:
        if action == "start":
            p.start(machine_id)
        elif action == "stop":
            p.stop(machine_id)
        elif action == "reboot":
            p.reboot(machine_id)
        elif action == "snapshot":
            snap = p.snapshot(machine_id, (body and body.name) or "snapshot")
            return {"ok": True, "snapshot_id": snap}
        elif action == "restore":
            if not body or not body.name:
                raise HTTPException(400, "falta el snapshot_id en 'name'")
            p.restore(machine_id, body.name)
        elif action == "reset":
            p.destroy_session(machine_id)
        else:
            raise HTTPException(400, f"acción desconocida: {action}")
        STORE.audit("local", f"vm.{action}", f"{provider_id}/{machine_id}")
        return {"ok": True}
    except (KeyError, RuntimeError) as e:
        raise HTTPException(409, str(e))


@app.get("/api/vms/{provider_id}/{machine_id}/screen")
def vm_screen(provider_id: str, machine_id: str):
    p = PROVIDERS.get(provider_id)
    if p is None:
        raise HTTPException(404, "proveedor desconocido")
    try:
        return p.screen_state(machine_id)
    except KeyError as e:
        raise HTTPException(404, str(e))


@app.get("/api/layouts")
def layouts():
    return known_layouts()


@app.get("/api/commands")
def commands():
    return {"language_version": LANGUAGE_VERSION,
            "commands": COMMANDS,
            "index": {k: v["status"] for k, v in command_index().items()}


}


@app.post("/api/validate")
def validate(body: ValidateIn):
    return {"issues": validate_source(body.code)}


# --- proyectos ---

@app.get("/api/projects")
def list_projects():
    return STORE.list_projects()


@app.post("/api/projects")
async def create_project(body: ProjectIn, request: Request):
    await require_key(request)
    return STORE.create_project(body.name, body.code, body.description,
                                body.target_os, body.layout)


@app.get("/api/projects/{pid}")
def get_project(pid: str):
    p = STORE.get_project(pid)
    if p is None:
        raise HTTPException(404, "proyecto no encontrado")
    return p


@app.put("/api/projects/{pid}")
async def update_project(pid: str, body: ProjectPatch, request: Request):
    await require_key(request)
    p = STORE.update_project(pid, body.code, body.name, body.description,
                             body.target_os, body.layout,
                             body.save_version, body.message)
    if p is None:
        raise HTTPException(404, "proyecto no encontrado")
    return p


@app.delete("/api/projects/{pid}")
def delete_project(pid: str):
    if not STORE.delete_project(pid):
        raise HTTPException(404, "proyecto no encontrado")
    return {"ok": True}


@app.post("/api/projects/{pid}/duplicate")
def duplicate_project(pid: str):
    p = STORE.duplicate_project(pid)
    if p is None:
        raise HTTPException(404, "proyecto no encontrado")
    return p


@app.get("/api/projects/{pid}/versions")
def project_versions(pid: str):
    if STORE.get_project(pid) is None:
        raise HTTPException(404, "proyecto no encontrado")
    return STORE.list_versions(pid)


@app.get("/api/projects/{pid}/versions/{version_no}")
def project_version(pid: str, version_no: int):
    v = STORE.get_version(pid, version_no)
    if v is None:
        raise HTTPException(404, "versión no encontrada")
    return v


# --- ejecuciones ---

@app.post("/api/executions")
def start_execution(body: ExecutionIn):
    if not body.code.strip():
        raise HTTPException(400, "payload vacío")
    issues = validate_source(body.code)
    errors = [i for i in issues if i["level"] == "error"]
    if errors:
        raise HTTPException(422, {"message": "el payload tiene errores de "
                                          "sintaxis; corríjalos antes de "
                                          "ejecutar", "issues": errors})
    opts = dict(body.options or {})
    if opts.get("delay_scale", 0.5) == 1.0 and MAX_EXEC_SECONDS:
        opts.setdefault("max_loop_iterations", 100000)
    try:
        eid = MANAGER.start(body.code, body.layout, body.provider,
                            body.machine_id, body.breakpoints, opts,
                            body.target_os, body.payload_name, body.project_id)
    except (KeyError, RuntimeError) as e:
        raise HTTPException(409, str(e))
    return {"execution_id": eid}


@app.get("/api/executions")
def list_executions():
    return STORE.list_executions()


@app.get("/api/executions/{eid}")
def get_execution(eid: str):
    meta = STORE.get_execution(eid)
    if meta is None:
        raise HTTPException(404, "ejecución no encontrada")
    runner = MANAGER.get(eid)
    out = {"meta": meta, "events": STORE.get_events(eid)}
    if runner is not None:
        out["state"] = runner.state()
    return out


@app.post("/api/executions/{eid}/control")
def control_execution(eid: str, body: ControlIn):
    runner = MANAGER.get(eid)
    if runner is None:
        raise HTTPException(404, "ejecución no activa")
    ok = runner.control(body.action, mode=body.mode or "into",
                        lines=body.lines or [])
    if not ok:
        raise HTTPException(400, f"acción desconocida: {body.action}")
    return {"ok": True, "state": runner.dbg.state()}


@app.get("/api/executions/{eid}/state")
def execution_state(eid: str):
    runner = MANAGER.get(eid)
    if runner is None:
        raise HTTPException(404, "ejecución no activa")
    return runner.state()


# --- WebSocket ---

@app.websocket("/ws/executions/{eid}")
async def ws_execution(ws: WebSocket, eid: str):
    runner = MANAGER.get(eid)
    await ws.accept()
    if runner is None:
        await ws.send_json({"t": "error", "message": "ejecución no activa"})
        await ws.close()
        return
    MANAGER.subscribe(eid, ws)
    try:
        for event in runner.sink.buffer:
            await ws.send_json(event)
        while True:
            msg = await ws.receive_json()
            action = msg.get("action")
            if action:
                runner.control(action, mode=msg.get("mode", "into"),
                               lines=msg.get("lines", []))
    except WebSocketDisconnect:
        pass
    finally:
        MANAGER.unsubscribe(eid, ws)


# --- estático ---

@app.get("/")
def index():
    if os.path.exists(FRONTEND):
        return FileResponse(FRONTEND)
    return JSONResponse({"error": "frontend no encontrado",
                         "hint": "genere frontend/index.html"}, status_code=500)