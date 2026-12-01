"""Gestor de ejecuciones de DuckyLab.

Ejecuta payloads en hilos con el motor DuckyScript, conecta el
``DebugController`` con los controles de la API y difunde eventos por
WebSocket. El proveedor seleccionado determina DÓNDE se ejecuta el
payload; no existe canal hacia el host.
"""
from __future__ import annotations

import threading
import time

from duckylab_engine import (DebugController, Interpreter, LANGUAGE_VERSION,
                             parse_program)
from duckylab_engine.errors import DuckyError, DuckySyntaxError

from .providers.base import VirtualizationProvider


class SinkBroadcaster:
    """Recibe eventos del motor: difunde por WS y persiste."""

    def __init__(self, execution_id: str, manager, store):
        self.execution_id = execution_id
        self.manager = manager
        self.store = store
        self.buffer: list[dict] = []
        self._seq = 0
        self._lock = threading.Lock()

    def emit(self, event: dict):
        with self._lock:
            event = dict(event)
            event["seq"] = self._seq
            event["ts"] = time.time()
            self._seq += 1
            self.buffer.append(event)
        try:
            self.store.append_event(self.execution_id, event["seq"], event)
        except Exception:  # noqa: BLE001
            pass
        self.manager.broadcast(self.execution_id, event)


class ExecutionRunner:
    """Una ejecución: hilo + controlador de depuración + resultado."""

    def __init__(self, execution_id: str, code: str, layout: str,
                 provider: VirtualizationProvider, machine_id: str,
                 breakpoints: list[int], options: dict, target_os: str,
                 manager, store):
        self.id = execution_id
        self.code = code
        self.layout = layout
        self.provider = provider
        self.machine_id = machine_id
        self.target_os = target_os
        self.options = options
        self.manager = manager
        self.store = store
        self.sink = SinkBroadcaster(execution_id, manager, store)
        self.dbg = DebugController(sink=self.sink)
        self.dbg.set_breakpoints(breakpoints or [])
        self.result: dict = {"result": "running"}
        self.error: str = ""
        self._t0 = time.time()
        self._thread = threading.Thread(target=self._run, daemon=True,
                                        name=f"exec-{execution_id}")
        self._thread.start()

    def _run(self):
        try:
            program = parse_program(self.code, file=f"payload-{self.id}.duck")
        except DuckySyntaxError as e:
            self.sink.emit({"t": "error", **e.to_dict()})
            self._finish("error", e.to_dict())
            return
        provider_injector = self.provider.injector_for(self.machine_id,
                                                       layout=self.layout)
        interp = Interpreter(program, layout=self.layout,
                             injector=provider_injector, sink=self.sink,
                             debugger=self.dbg, options=self.options)
        self.interp = interp
        self.sink.emit({"t": "execution_started",
                        "language_version": LANGUAGE_VERSION,
                        "layout": self.layout, "provider": self.provider.id,
                        "machine": self.machine_id})
        try:
            res = interp.run()
            self._finish(res["result"])
        except DuckyError as e:
            self.sink.emit({"t": "error", **e.to_dict()})
            self._finish("error", e.to_dict())
        except Exception as e:  # noqa: BLE001
            self.sink.emit({"t": "error", "code": "DUCKY-R099",
                            "message": f"error interno: {e}"})
            self._finish("error", {"code": "DUCKY-R099", "message": str(e),
                                   "line": None, "col": None})

    def _finish(self, result: str, error: dict | None = None):
        duration = (time.time() - self._t0) * 1000
        self.result = {"result": result, "duration_ms": round(duration, 2)}
        self.error = error or ""
        self.sink.emit({"t": "execution_finished", "result": result,
                        "duration_ms": round(duration, 2),
                        "error": error})
        self.store.finish_execution(self.id, result,
                                    (error or {}).get("message", "") if error else "",
                                    duration)

    # ------------------------------------------------------------ controles
    def control(self, action: str, **kw) -> bool:
        if action == "pause":
            self.dbg.pause()
        elif action == "resume":
            self.dbg.resume()
        elif action == "stop":
            self.dbg.stop()
        elif action == "step":
            self.dbg.step(kw.get("mode", "into"))
        elif action == "set_breakpoints":
            self.dbg.set_breakpoints(kw.get("lines", []))
        else:
            return False
        return True

    def state(self) -> dict:
        out = {"id": self.id, "result": self.result,
               "breakpoints": self.dbg.breakpoints(),
               "vars": self.interp.vars_snapshot() if hasattr(self, "interp") else {},
               "timeline_tail": (self.interp.timeline[-20:] if
                                 hasattr(self, "interp") else [])}
        if hasattr(self, "provider"):
            try:
                out["screen"] = self.provider.screen_state(self.machine_id)
            except Exception:  # noqa: BLE001
                out["screen"] = None
        return out

    def alive(self) -> bool:
        return self._thread.is_alive()


class ExecutionManager:
    def __init__(self, store, providers: dict[str, VirtualizationProvider]):
        self.store = store
        self.providers = providers
        self.executions: dict[str, ExecutionRunner] = {}
        self._ws_subs: dict[str, set] = {}

    # ------------------------------------------------------------- WebSockets
    def subscribe(self, execution_id: str, ws) -> None:
        self._ws_subs.setdefault(execution_id, set()).add(ws)

    def unsubscribe(self, execution_id: str, ws) -> None:
        self._ws_subs.get(execution_id, set()).discard(ws)

    def broadcast(self, execution_id: str, event: dict) -> None:
        dead = []
        for ws in self._ws_subs.get(execution_id, set()):
            try:
                ws.send_json(event)
            except Exception:  # noqa: BLE001
                dead.append(ws)
        for ws in dead:
            self.unsubscribe(execution_id, ws)

    # ------------------------------------------------------------- ejecutar
    def start(self, code: str, layout: str, provider_id: str, machine_id: str,
              breakpoints: list[int], options: dict, target_os: str,
              payload_name: str, project_id: str | None = None) -> str:
        provider = self.providers.get(provider_id)
        if provider is None:
            raise KeyError(f"proveedor desconocido: {provider_id}")
        st = provider.availability()
        if not st.available:
            raise RuntimeError(f"proveedor no disponible: {st.reason}")
        from duckylab_engine import LANGUAGE_VERSION
        eid = self.store.start_execution({
            "project_id": project_id, "payload_name": payload_name,
            "language_version": LANGUAGE_VERSION, "target_os": target_os,
            "provider": provider_id, "machine_id": machine_id,
            "layout": layout, "mode": "debug" if breakpoints else "run",
            "breakpoints": breakpoints})
        runner = ExecutionRunner(eid, code, layout, provider, machine_id,
                                 breakpoints, options, target_os, self,
                                 self.store)
        self.executions[eid] = runner
        return eid

    def get(self, eid: str) -> ExecutionRunner | None:
        return self.executions.get(eid)
