import os
import sys
import time

import pytest

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BACKEND_DIR)          # backend/duckylab_backend
from fastapi.testclient import TestClient  # noqa: E402

from duckylab_backend.main import app, STORE, MANAGER  # noqa: E402

client = TestClient(app)


def wait_result(eid: str, timeout: float = 15.0) -> dict:
    end = time.time() + timeout
    while time.time() < end:
        data = client.get(f"/api/executions/{eid}").json()
        if data["meta"]["result"] != "running":
            return data
        time.sleep(0.05)
    raise TimeoutError("la ejecución no terminó")


def screen_state(eid: str) -> dict:
    return client.get(f"/api/executions/{eid}/state").json()["screen"]


# ------------------------------------------------------------------ sistema
def test_health():
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_audit_reports_honest_kvm_unavailability():
    r = client.get("/api/audit")
    data = r.json()
    assert data["providers"]["simulator"]["available"] is True
    qemu = data["providers"]["qemu-kvm"]
    assert qemu["available"] is False
    assert "motivo" in qemu["reason"] or qemu["reason"]  # siempre con motivo
    assert "/dev/kvm" in qemu["reason"] or "máquinas" in qemu["reason"]


def test_vms_never_fake_running():
    r = client.get("/api/vms")
    vms = r.json()
    sim = next(v for v in vms if v["provider"] == "simulator")
    assert sim["available"] is True
    assert sim["injection_level"] == "simulation"
    for m in sim["machines"]:
        assert "(SIMULADO)" in m["label"]
    qemu = next(v for v in vms if v["provider"] == "qemu-kvm")
    assert qemu["available"] is False
    assert all(m["state"] != "running" for m in qemu["machines"])
    mac = next(v for v in vms if v["provider"] == "macos-apple")
    assert mac["available"] is False
    assert "Apple" in mac["reason"]


# ----------------------------------------------------------------- proyectos
def test_project_crud_and_versions():
    p = client.post("/api/projects", json={"name": "Prueba API",
                                           "code": "STRINGLN hola"}).json()
    pid = p["id"]
    assert p["name"] == "Prueba API"
    upd = client.put(f"/api/projects/{pid}",
                     json={"code": "STRINGLN hola\nSTRINGLN adios",
                           "save_version": True, "message": "v2"}).json()
    assert upd["code"].count("STRINGLN") == 2
    dup = client.post(f"/api/projects/{pid}/duplicate").json()
    assert dup["name"] == "Prueba API (copia)"
    vers = client.get(f"/api/projects/{pid}/versions").json()
    assert len(vers) == 2
    got = client.get(f"/api/projects/{pid}/versions/{vers[0]['version_no']}").json()
    assert "adios" in got["code"]
    assert client.delete(f"/api/projects/{pid}").json()["ok"]
    assert client.delete(f"/api/projects/{dup['id']}").json()["ok"]


def test_validate_endpoint():
    # el validador corta en el primer error de sintaxis; se comprueba por parte
    warn = client.post("/api/validate", json={"code": "DELAY 5"}).json()["issues"]
    assert any(i["code"] == "DUCKY-W003" for i in warn)
    err = client.post("/api/validate", json={"code": "ESTO MAL"}).json()["issues"]
    assert any(i["level"] == "error" for i in err)


# ----------------------------------------------------------------- ejecuciones
NOTEPAD_PAYLOAD = "STRINGLN Hola laboratorio"


def test_e2e_typing_in_simulated_notepad():
    r = client.post("/api/executions", json={
        "code": NOTEPAD_PAYLOAD, "layout": "en-us",
        "provider": "simulator", "machine_id": "sim-windows",
        "target_os": "WINDOWS", "payload_name": "escribir texto"})
    assert r.status_code == 200
    eid = r.json()["execution_id"]
    data = wait_result(eid)
    assert data["meta"]["result"] == "completed"
    kinds = [e["t"] for e in data["events"]]
    assert "keystroke" in kinds and "execution_finished" in kinds
    st = screen_state(eid)
    assert st["simulated"] is True
    notepad = next(w for w in st["windows"] if w["app"] == "notepad")
    assert "Hola laboratorio" in notepad["text"]
    # metadatos de ejecución completos (requisito del encargo)
    meta = data["meta"]
    assert meta["language_version"].startswith("DuckyScript")
    assert meta["target_os"] == "WINDOWS"
    assert meta["layout"] == "en-us"
    assert meta["provider"] == "simulator"
    assert meta["duration_ms"] > 0


def test_e2e_shortcut_opens_run_dialog_and_app():
    code = "GUI r\nDELAY 100\nSTRINGLN notepad\nDELAY 100"
    r = client.post("/api/executions", json={
        "code": code, "layout": "en-us", "provider": "simulator",
        "machine_id": "sim-windows", "target_os": "WINDOWS",
        "options": {"delay_scale": 0.01}})
    data = wait_result(r.json()["execution_id"])
    assert data["meta"]["result"] == "completed"
    st = screen_state(r.json()["execution_id"])
    apps = [w["app"] for w in st["windows"]]
    assert "run" in apps or "terminal" in apps


def test_e2e_modifiers_and_delays():
    code = ("HOLD SHIFT\nSTRING abc\nRELEASE SHIFT\nDELAY 100\n"
            "CTRL ALT DELETE")
    r = client.post("/api/executions", json={
        "code": code, "layout": "en-us", "provider": "simulator",
        "machine_id": "sim-windows", "options": {"delay_scale": 0.01}})
    data = wait_result(r.json()["execution_id"])
    assert data["meta"]["result"] == "completed"
    st = screen_state(r.json()["execution_id"])
    notepad = next(w for w in st["windows"] if w["app"] == "notepad")
    assert "ABC" in notepad["text"]      # Shift sostenido compone mayúsculas
    combos = [e for e in data["events"] if e["t"] == "combo"]
    assert any(e["mods"] == ["CTRL", "ALT"] and e["key"] == "DELETE"
               for e in combos)
    assert any(e["t"] == "delay" for e in data["events"])


def test_e2e_syntax_error_rejected_before_running():
    r = client.post("/api/executions", json={
        "code": "WHILE ( 1 == 1 )\nSTRING sin fin", "provider": "simulator",
        "machine_id": "sim-windows"})
    assert r.status_code == 422
    issues = r.json()["detail"]["issues"]
    assert issues[0]["line"] == 1 and issues[0]["col"] == 1


def test_e2e_breakpoints_pause_and_resume():
    code = "STRING uno\nSTRING dos\nSTRING tres"
    r = client.post("/api/executions", json={
        "code": code, "provider": "simulator", "machine_id": "sim-windows",
        "breakpoints": [2]})
    eid = r.json()["execution_id"]
    end = time.time() + 10
    state = None
    while time.time() < end:
        state = client.get(f"/api/executions/{eid}/state").json()
        if state["result"].get("result") == "stopped" or \
                any(e.get("t") == "bp_hit" for e in
                    client.get(f"/api/executions/{eid}").json()["events"]):
            break
        time.sleep(0.05)
    events = client.get(f"/api/executions/{eid}").json()["events"]
    assert any(e.get("t") == "bp_hit" and e.get("line") == 2 for e in events)
    st = client.get(f"/api/executions/{eid}/state").json()
    assert "$I" not in st["vars"]  # sin variables: contexto vacío válido
    r2 = client.post(f"/api/executions/{eid}/control", json={"action": "resume"})
    assert r2.json()["ok"] is True
    data = wait_result(eid)
    assert data["meta"]["result"] == "completed"
    notepad = next(w for w in screen_state(eid)["windows"]
                   if w["app"] == "notepad")
    assert "unodos" in notepad["text"].replace(" ", "").replace("\n", "") or \
        "dos" in notepad["text"]


def test_e2e_interrupt_execution():
    code = "VAR $I = 0\nWHILE ( 1 == 1 )\n$I = ( $I + 1 )\nEND_WHILE"
    r = client.post("/api/executions", json={
        "code": code, "provider": "simulator", "machine_id": "sim-windows"})
    eid = r.json()["execution_id"]
    time.sleep(0.3)
    ctl = client.post(f"/api/executions/{eid}/control", json={"action": "stop"})
    assert ctl.json()["ok"] is True
    data = wait_result(eid)
    assert data["meta"]["result"] == "stopped"


def test_e2e_keyboard_layout_differences():
    # ñ+@ con distribución ES-ES: se escriben (AltGr y posición ñ correctas)
    r = client.post("/api/executions", json={
        "code": "STRING ñ@", "layout": "es-es", "provider": "simulator",
        "machine_id": "sim-windows"})
    data = wait_result(r.json()["execution_id"])
    st = screen_state(r.json()["execution_id"])
    notepad = next(w for w in st["windows"] if w["app"] == "notepad")
    assert "ñ@" in notepad["text"]
    # con EN-US el ñ no existe: advertencia y no se escribe
    r2 = client.post("/api/executions", json={
        "code": "STRING ñ", "layout": "en-us", "provider": "simulator",
        "machine_id": "sim-windows"})
    data2 = wait_result(r2.json()["execution_id"])
    assert any(e["t"] == "unmapped_char" for e in data2["events"])


def test_e2e_snapshot_and_restore():
    r = client.post("/api/executions", json={
        "code": "STRING base", "provider": "simulator",
        "machine_id": "sim-linux", "target_os": "LINUX"})
    eid = r.json()["execution_id"]
    wait_result(eid)
    snap = client.post("/api/vms/simulator/sim-linux/snapshot",
                       json={"name": "base"}).json()["snapshot_id"]
    assert snap
    r2 = client.post("/api/executions", json={
        "code": "STRING extra", "provider": "simulator",
        "machine_id": "sim-linux"})
    wait_result(r2.json()["execution_id"])
    st = screen_state(r2.json()["execution_id"])
    notepad = next(w for w in st["windows"] if w["app"] == "notepad")
    assert "baseextra" in notepad["text"]
    rr = client.post("/api/vms/simulator/sim-linux/restore",
                     json={"name": snap})
    assert rr.json()["ok"] is True
    st = client.get("/api/vms/simulator/sim-linux/screen").json()
    notepad = next(w for w in st["windows"] if w["app"] == "notepad")
    assert "extra" not in notepad["text"] and "base" in notepad["text"]


def test_qemu_execution_refused_with_reason():
    r = client.post("/api/executions", json={
        "code": "STRING x", "provider": "qemu-kvm", "machine_id": "inexistente"})
    assert r.status_code == 409
    assert "no disponible" in r.json()["detail"]


def test_execution_history_recorded():
    hist = client.get("/api/executions").json()
    assert len(hist) >= 5
    sample = hist[0]
    for field in ("payload_name", "language_version", "target_os", "provider",
                  "layout", "started_at", "duration_ms", "result"):
        assert field in sample
