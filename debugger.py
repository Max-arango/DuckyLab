"""Controlador de depuración (debugger) del motor DuckyScript.

Permite:
  - breakpoints por línea de código
  - ejecución continua (run), pausa, reanudación y parada
  - paso a paso: step into / step over / step out
  - sincronización con la máquina virtual o el escritorio simulado:
    mientras el payload está pausado, la UI puede mostrar la pantalla
    de la máquina antes de continuar (el intérprete no inyecta nada).

El intérprete llama a ``before_statement(node, depth)`` desde su hilo de
ejecución; los controles (pause/resume/stop/step) se invocan desde el
hilo de la API/UI y son seguros para hilos.
"""
from __future__ import annotations

import threading

from .errors import StopPayload


class DebugController:
    RUN = "RUN"
    PAUSED = "PAUSED"
    STOPPED = "STOPPED"

    def __init__(self, sink=None):
        # sink.emit(dict) para eventos del debugger (bp_hit, paused…)
        self._sink = sink
        self._lock = threading.Lock()
        self._resume = threading.Event()
        self._breakpoints: set[int] = set()
        self._state = self.RUN
        self._stop_requested = False
        self._pause_requested = False
        self._step_mode: str | None = None      # "into" | "over" | "out"
        self._step_base_depth = 0
        self._current_depth = 0

    # ------------------------------------------------------- controles (API)
    def set_breakpoints(self, lines: list[int]) -> None:
        with self._lock:
            self._breakpoints = set(int(x) for x in lines)

    def add_breakpoint(self, line: int) -> None:
        with self._lock:
            self._breakpoints.add(int(line))

    def remove_breakpoint(self, line: int) -> None:
        with self._lock:
            self._breakpoints.discard(int(line))

    def breakpoints(self) -> list[int]:
        with self._lock:
            return sorted(self._breakpoints)

    def pause(self) -> None:
        with self._lock:
            self._pause_requested = True

    def resume(self) -> None:
        with self._lock:
            self._step_mode = None
            self._state = self.RUN
            self._pause_requested = False
        self._resume.set()

    def step(self, mode: str = "into") -> None:
        """Ejecuta hasta la siguiente instrucción según el modo."""
        with self._lock:
            if self._state != self.PAUSED:
                return  # solo tiene sentido estando pausado
            self._step_mode = mode
            self._state = self.RUN
        self._resume.set()

    def stop(self) -> None:
        with self._lock:
            self._stop_requested = True
        self._resume.set()   # despertar si estaba pausado

    def state(self) -> str:
        with self._lock:
            return self._state

    # ------------------------------------------------- gateway intérprete
    def before_statement(self, line: int, depth: int) -> None:
        """Llamado por el intérprete antes de ejecutar cada sentencia."""
        self._current_depth = depth
        if self._stop_requested:
            raise StopPayload("payload detenido por el usuario", line=line,
                              code="DUCKY-R010")
        with self._lock:
            hit_bp = line in self._breakpoints
            pending = self._pause_requested
            stepping = (self._step_mode is not None)
            step_mode = self._step_mode

        should_stop = False
        reason = ""
        if hit_bp:
            should_stop, reason = True, "breakpoint"
        elif pending:
            should_stop, reason = True, "pausa solicitada"
        elif stepping:
            if step_mode == "into":
                should_stop, reason = True, "step-into"
            elif step_mode == "over" and depth <= self._step_base_depth:
                should_stop, reason = True, "step-over"
            elif step_mode == "out" and depth < self._step_base_depth:
                should_stop, reason = True, "step-out"

        if not should_stop:
            return

        # entrar en pausa
        with self._lock:
            self._state = self.PAUSED
            self._pause_requested = False
            self._step_mode = None
            self._step_base_depth = depth
        self._resume.clear()
        if self._sink is not None:
            self._sink.emit({
                "t": "bp_hit" if reason == "breakpoint" else "paused",
                "reason": reason, "line": line,
                "state": "PAUSED",
            })
        self._resume.wait()          # hasta resume()/step()/stop()
        if self._stop_requested:
            raise StopPayload("payload detenido por el usuario", line=line,
                              code="DUCKY-R010")
        with self._lock:
            self._state = self.RUN

    def snapshot(self) -> dict:
        with self._lock:
            return {"state": self._state,
                    "breakpoints": sorted(self._breakpoints),
                    "stop_requested": self._stop_requested}
