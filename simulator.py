"""Proveedor de escritorio simulado (nivel de inyección A: simulación).

Implementa un escritorio virtual con estado real (ventanas, foco, teclado,
lock-keys, snapshots) que consume las pulsaciones físicas del motor y las
composiciona como lo haría el sistema huésped. NO es una máquina virtual
ni un sistema operativo real: es un laboratorio de entrada de teclado,
etiquetado siempre como "SIMULADO" en la interfaz.

Los payloads no ejecutan comandos ni acceden a red/archivos: solo se
reproduce el efecto del teclado.
"""
from __future__ import annotations

import copy
import json
import time
import uuid

from duckylab_engine.keyboard import (HID, DUCKY_KEY_STROKES, LAYOUTS,
                                      DEAD_KEY_STROKE, DEAD_COMPOSITION,
                                      Stroke)

from .base import MachineInfo, ProviderStatus, VirtualizationProvider

MODIFIER_HIDS = {HID["LCTRL"], HID["RCTRL"], HID["LSHIFT"], HID["RSHIFT"],
                 HID["LALT"], HID["RALT"], HID["LGUI"], HID["RGUI"]}


def _reverse_map(layout: str) -> dict[str, str]:
    """(tecla_xkb|mods_ordenados) → carácter, y teclas muertas → 'DEAD:x'."""
    table: dict[str, str] = {}
    for ch, strokes in LAYOUTS[layout].items():
        s = strokes[0]
        table[f"{s.xkb_key}|{','.join(sorted(s.mods))}"] = ch
    for dead, s in DEAD_KEY_STROKE.get(layout, {}).items():
        table[f"{s.xkb_key}|{','.join(sorted(s.mods))}"] = f"DEAD:{dead}"
    return table


class SimulatedDesktop:
    """Modelo de escritorio: ventana de texto, terminal, diálogo Ejecutar."""

    def __init__(self, machine_id: str, os_name: str, layout: str):
        self.machine_id = machine_id
        self.os_name = os_name
        self.layout = layout
        self._rmap = _reverse_map(layout)
        self.locks = {"CAPSLOCK": False, "NUMLOCK": False, "SCROLLOCK": False}
        self.held: set[str] = set()          # modificadores físicamente presionados (HOLD)
        self.pending_dead: str | None = None
        self.windows: list[dict] = []
        self.focus: str | None = None
        self.log: list[str] = []
        self._reset()

    # ------------------------------------------------------------- estado
    def _reset(self):
        label = "Bloc de notas" if self.os_name == "WINDOWS" else "Editor de texto"
        term = "Símbolo del sistema" if self.os_name == "WINDOWS" else "Terminal"
        self.windows = [
            {"app": "notepad", "title": label, "text": "", "saved": True},
            {"app": "terminal", "title": term, "lines": [""], "note": None},
        ]
        self.focus = "notepad"
        self.pending_dead = None
        self.log = [f"[{self.machine_id}] escritorio simulado iniciado "
                    f"({self.os_name}, distribución {self.layout})"]

    def state(self) -> dict:
        return {
            "machine": self.machine_id, "os": self.os_name,
            "layout": self.layout, "windows": copy.deepcopy(self.windows),
            "focus": self.focus, "locks": dict(self.locks),
            "held": sorted(self.held), "log": list(self.log[-30:]),
            "simulated": True,
        }

    def _win(self, app: str) -> dict | None:
        return next((w for w in self.windows if w["app"] == app), None)

    def _emit(self, kind: str, **kw):
        if self._on_event:
            self._on_event({"t": kind, **kw})

    # ------------------------------------------------------------- teclado
    def on_stroke(self, stroke: Stroke, line: int):
        """Recibe una pulsación física del motor y la procesa."""
        hid = stroke.hid
        if hid in MODIFIER_HIDS:
            return  # los modificadores llegan por hold/combo
        name = stroke.xkb_key
        mods = set(stroke.mods) | self.held
        if name == "ENTER":
            self._enter()
        elif name == "BACKSPACE":
            self._backspace()
        elif name == "CAPSLOCK":
            self.locks["CAPSLOCK"] = not self.locks["CAPSLOCK"]
            self._emit("lockkey", key="CAPSLOCK", state=self.locks["CAPSLOCK"])
        elif name == "NUMLOCK":
            self.locks["NUMLOCK"] = not self.locks["NUMLOCK"]
        elif name == "SCROLLOCK":
            self.locks["SCROLLOCK"] = not self.locks["SCROLLOCK"]
        elif name == "ESC":
            self._emit("key", key="ESC", note="ESC no cierra ventanas simuladas")
        elif name == "TAB":
            self._type_char("\t")
        else:
            ch = self._char_for(name, mods)
            if ch is not None:
                self._consume(ch)
        self._emit("screen", state=self.state())

    def _char_for(self, key: str, mods: set[str]) -> str | None:
        rmap = self._rmap
        mset = set(mods)
        # buscar en el mapa inverso (cualquier tecla imprimible registrada:
        # letras, dígitos, SPACE y signos de la distribución)
        candidates = [",".join(sorted(mset))]
        eff = set(mset)
        if self.locks["CAPSLOCK"]:
            # Bloq Mayús: para letras equivale a mantener Shift
            if "SHIFT" in eff:
                eff.discard("SHIFT")
            else:
                eff.add("SHIFT")
            candidates.insert(0, ",".join(sorted(eff)))
        if "ALTGR" in mset:      # algunos consumidores marcan AltGr como Ctrl+Alt
            candidates += ["CTRL,ALT", "ALT"]
        ch = None
        for cand in candidates:
            ch = rmap.get(f"{key}|{cand}")
            if ch is not None:
                break
        if ch is None:
            return None
        if ch.startswith("DEAD:"):
            self.pending_dead = ch[5:]
            return None    # la tecla muerta no produce carácter aún
        return ch

    def _consume(self, ch: str):
        if self.pending_dead:
            dead = self.pending_dead
            self.pending_dead = None
            composed = DEAD_COMPOSITION.get(dead, {}).get(ch)
            if composed:
                self._type_char(composed)
                return
            if ch == " ":
                self._type_char(dead)     # tecla muerta + espacio = el acento
                return
            self._type_char(dead)         # composición imposible: ambos
        self._type_char(ch)

    def _enter(self):
        if self.focus == "run":
            self._run_command()
        elif self.focus == "terminal":
            w = self._win("terminal")
            cmd = w["lines"][-1]
            w["lines"].append("")
            w["note"] = ("[SIMULADOR] los comandos no se ejecutan: esto es un "
                         "escritorio de prueba, no un SO real")
            self._emit("log", level="info", msg=f"terminal: comando tecleado "
                       f"(no ejecutado): {cmd!r}")
        elif self.focus == "notepad":
            self._win("notepad")["text"] += "\n"

    def _backspace(self):
        if self.focus == "notepad":
            w = self._win("notepad")
            w["text"] = w["text"][:-1]
        elif self.focus == "terminal":
            w = self._win("terminal")
            w["lines"][-1] = w["lines"][-1][:-1]
        elif self.focus == "run":
            self.run_text = self.run_text[:-1]

    def _type_char(self, ch: str):
        if self.focus == "notepad":
            self._win("notepad")["text"] += ch
            self._win("notepad")["saved"] = False
        elif self.focus == "terminal":
            self._win("terminal")["lines"][-1] += ch
        elif self.focus == "run":
            self.run_text += ch

    # -------------------------------------------------------------- combos
    def on_combo(self, mods, key: str, line: int):
        mset = set(mods)
        if "GUI" in mset and key == "R":
            if not self._win("run"):
                self.windows.append({"app": "run", "title": "Ejecutar",
                                     "hint": "Escriba el nombre de un programa"})
            self.run_text = ""
            self.focus = "run"
            self._emit("log", level="info",
                       msg="combo GUI+R: se abre el diálogo Ejecutar (simulado)")
        elif mset == {"CTRL"} and key == "S" and self.focus == "notepad":
            self._win("notepad")["saved"] = True
            self._emit("log", level="info", msg="Ctrl+S: documento guardado (simulado)")
        elif mset == {"ALT"} and key == "F4":
            if self.focus and self.focus != "desktop":
                closed = self.focus
                self.windows = [w for w in self.windows if w["app"] != closed]
                self.focus = self.windows[0]["app"] if self.windows else "desktop"
                self._emit("log", level="info", msg=f"Alt+F4: ventana {closed} cerrada")
        elif key == "" and mset:
            self._emit("log", level="info",
                       msg=f"pulsación de modificadores solos: {'+'.join(mset)}")
        else:
            self._emit("log", level="info",
                       msg=f"combo {'+'.join(sorted(mset))}{'+' + key if key else ''} "
                           "(sin acción asignada en el escritorio simulado)")
        self._emit("screen", state=self.state())

    def on_hold(self, key: str):
        if key in ("SHIFT", "CTRL", "ALT", "GUI"):
            self.held.add(key)

    def on_release(self, key: str):
        self.held.discard(key)

    def _run_command(self):
        cmd = self.run_text.strip().lower()
        self.windows = [w for w in self.windows if w["app"] != "run"]
        self.focus = "notepad"
        known = {"notepad": "notepad", "terminal": "terminal",
                 "cmd": "terminal", "editor": "notepad"}
        if cmd in known:
            app = known[cmd]
            if not self._win(app):
                label = ("Bloc de notas" if app == "notepad" else
                         ("Símbolo del sistema" if self.os_name == "WINDOWS"
                          else "Terminal"))
                win = {"app": app, "title": label}
                if app == "notepad":
                    win.update({"text": "", "saved": True})
                else:
                    win.update({"lines": [""], "note": None})
                self.windows.append(win)
            self.focus = app
            self._emit("log", level="info",
                       msg=f"Ejecutar: se abre '{cmd}' (simulado)")
        elif cmd:
            self._emit("log", level="warning",
                       msg=f"Ejecutar: '{cmd}' no está disponible en el "
                           "escritorio simulado (solo notepad/terminal)")

    def on_reset(self):
        self._reset()
        self._emit("screen", state=self.state())


class SimulatorInjector:
    """Inyector que dirige las pulsaciones del motor al escritorio simulado."""

    def __init__(self, desktop: SimulatedDesktop):
        self.desktop = desktop

    def keystroke(self, stroke, line: int) -> None:
        self.desktop.on_stroke(stroke, line)

    def combo(self, mods, key: str, line: int) -> None:
        self.desktop.on_combo(mods, key, line)

    def hold(self, key: str, line: int) -> None:
        self.desktop.on_hold(key)

    def release(self, key: str, line: int) -> None:
        self.desktop.on_release(key)

    def reset(self) -> None:
        pass


class SimulatedDesktopProvider(VirtualizationProvider):
    """Máquinas simuladas: windows y linux. Nunca simula macOS."""

    id = "simulator"
    label = "Escritorio simulado (no es una VM)"

    def __init__(self):
        self._desktops: dict[str, SimulatedDesktop] = {}
        self._snapshots: dict[str, dict[str, dict]] = {}
        self._state: dict[str, str] = {}

    def _machines(self):
        return {
            "sim-windows": ("Windows (SIMULADO)", "WINDOWS", "en-us"),
            "sim-linux": ("Linux XFCE (SIMULADO)", "LINUX", "en-us"),
        }

    def _desktop(self, machine_id: str) -> SimulatedDesktop:
        if machine_id not in self._desktops:
            info = self._machines().get(machine_id)
            if info is None:
                raise KeyError(f"máquina simulada desconocida: {machine_id}")
            d = SimulatedDesktop(machine_id, info[1], info[2])
            d._on_event = self._binder.get(machine_id) if hasattr(self, "_binder") else None
            self._desktops[machine_id] = d
        return self._desktops[machine_id]

    def bind_emit(self, machine_id: str, emit):
        """Conecta el escritorio con un emisor de eventos (WS/sink)."""
        self._binder = getattr(self, "_binder", {})
        self._binder[machine_id] = emit
        if machine_id in self._desktops:
            self._desktops[machine_id]._on_event = emit

    def availability(self) -> ProviderStatus:
        return ProviderStatus(
            available=True,
            reason="laboratorio de teclado simulado: reproduce el efecto del "
                   "payload en un escritorio virtual; NO es un sistema "
                   "operativo real ni una VM",
            injection_level="simulation")

    def list_machines(self) -> list[MachineInfo]:
        out = []
        for mid, (label, os_name, _layout) in self._machines().items():
            out.append(MachineInfo(
                id=mid, label=label, os_name=os_name,
                state=self._state.get(mid, "running"), snapshots=sorted(
                    self._snapshots.get(mid, {}).keys())))
        return out

    def start(self, machine_id: str) -> None:
        self._state[machine_id] = "running"
        self._desktop(machine_id).on_reset()

    def stop(self, machine_id: str) -> None:
        self._state[machine_id] = "off"

    def reboot(self, machine_id: str) -> None:
        self._desktop(machine_id).on_reset()

    def snapshot(self, machine_id: str, name: str) -> str:
        snap_id = f"{name or 'snap'}-{uuid.uuid4().hex[:6]}"
        self._snapshots.setdefault(machine_id, {})[snap_id] = {
            "state": self._desktop(machine_id).state(),
            "ts": time.time()}
        return snap_id

    def restore(self, machine_id: str, snapshot_id: str) -> None:
        snaps = self._snapshots.get(machine_id, {})
        if snapshot_id not in snaps:
            raise KeyError(f"snapshot inexistente: {snapshot_id}")
        state = copy.deepcopy(snaps[snapshot_id]["state"])
        d = self._desktop(machine_id)
        d.windows = state["windows"]
        d.focus = state["focus"]
        d.locks = dict(state["locks"])
        d.log = list(state["log"]) + [f"[restaurado snapshot {snapshot_id}]"]
        d.pending_dead = None
        d._emit("screen", state=d.state())

    def injector_for(self, machine_id: str, emit=None, layout: str | None = None):
        d = self._desktop(machine_id)
        if emit is not None:
            d._on_event = emit
        if layout is not None and layout != d.layout:
            # la distribución elegida configura también el teclado del
            # huésped simulado (motor y guest deben coincidir; en VMs reales
            # el huésped decide según su propia configuración)
            d.layout = layout
            d._rmap = _reverse_map(layout)
            d.log.append(f"[teclado del huésped: {layout}]")
        return SimulatorInjector(d)

    def screen_state(self, machine_id: str) -> dict:
        return self._desktop(machine_id).state()

    def destroy_session(self, machine_id: str) -> None:
        self._desktop(machine_id).on_reset()
        self._snapshots.get(machine_id, {}).clear()
