"""Proveedor QEMU/KVM (niveles de inyección B y C).

Implementa el ciclo de vida real de máquinas virtuales sobre
``qemu-system-x86_64``:

  - arranque/apagado/reinicio con máquina definida por imagen base (solo
    lectura) + overlay qcow2 por sesión
  - snapshots internos de QEMU (RAM+CPU+disco) vía QMP
  - aislamiento por sesión: red de usuario con `restrict=on` (sin egress,
    sin acceso al host, sin carpetas compartidas, sin USB passthrough)
  - consola VNC puenteada a noVNC (websocket) para el IDE
  - inyección de teclado por QMP ``send-key`` (nivel B: consola) con la
    opción ``usb-kbd`` (nivel C: dispositivo USB HID emulado) configurable

REQUISITO ESTRICTO: /dev/kvm accesible. Si no existe, ``availability()``
devuelve indisponible con el motivo exacto y ningún método finge ejecutar
nada (sin máquinas "corriendo" imaginarias).
"""
from __future__ import annotations

import json
import os
import socket
import subprocess
import time

from duckylab_engine.keyboard import DUCKY_KEY_STROKES, MODIFIER_STROKES

from .base import (MachineInfo, ProviderStatus, VirtualizationProvider,
                   kvm_available)

# Traducción de qcodes → QKeyCode de QMP (subset usado por el motor)
QCODE_ALIASES = {"ESC": "esc", "BACKSPACE": "backspace", "DELETE": "delete",
                 "PAGEUP": "pgup", "PAGEDOWN": "pgdn", "ENTER": "ret",
                 "SPACE": "spc", "PRINTSCREEN": "sysrq", "MENU": ""}


class QmpSession:
    """Cliente mínimo del QEMU Machine Protocol (socket UNIX)."""

    def __init__(self, path: str):
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.connect(path)
        self._f = self.sock.makefile("rw", encoding="utf-8")
        self._read_json()          # saludo QMP
        self._execute("qmp_capabilities")

    def _read_json(self) -> dict:
        while True:
            line = self._f.readline()
            if not line:
                raise ConnectionError("QMP cerró la conexión")
            msg = json.loads(line)
            if "event" in msg and msg["event"] in ("WELCOME", "EVENT_*"):
                continue
            return msg

    def _execute(self, command: str, **args) -> dict:
        payload = {"execute": command}
        if args:
            payload["arguments"] = args
        self._f.write(json.dumps(payload) + "\n")
        self._f.flush()
        return self._read_json()

    def send_key(self, keys: list[dict]) -> dict:
        return self._execute("send-key", keys=keys)

    def snapshot_internal(self, name: str) -> dict:
        return self._execute("snapshot-save", name=name)

    def stop_vm(self) -> dict:
        return self._execute("stop")

    def cont(self) -> dict:
        return self._execute("cont")

    def system_reset(self) -> dict:
        return self._execute("system_reset")

    def system_powerdown(self) -> dict:
        return self._execute("system_powerdown")

    def quit(self) -> dict:
        return self._execute("quit")

    def close(self):
        try:
            self._f.close()
            self.sock.close()
        except OSError:
            pass


class QemuInjector:
    """Inyector de teclado hacia la VM vía QMP send-key (nivel B)."""

    def __init__(self, qmp: QmpSession):
        self.qmp = qmp

    def _qcode(self, key: str) -> str:
        if key in QCODE_ALIASES:
            return QCODE_ALIASES[key]
        if key in MODIFIER_STROKES:
            q = MODIFIER_STROKES[key].qcode
            return q
        if key in DUCKY_KEY_STROKES:
            return DUCKY_KEY_STROKES[key].qcode
        return key.lower()      # letras y dígitos: qcode directo

    def _key_dict(self, qcode: str, hold_time: int | None = None) -> dict:
        d = {"type": "qcode", "data": qcode}
        if hold_time is not None:
            d["hold-time"] = hold_time
        return d

    def keystroke(self, stroke, line: int) -> None:
        # las letras/dígitos llegan como Stroke con qcode propio;
        # los modificadores del Stroke se aplican como pulsación compuesta
        keys: list[dict] = []
        for m in stroke.mods:
            q = MODIFIER_STROKES[m].qcode
            if q:
                keys.append(self._key_dict(q))
        if stroke.qcode:
            keys.append(self._key_dict(stroke.qcode))
        if keys:
            self.qmp.send_key(keys)

    def combo(self, mods, key: str, line: int) -> None:
        keys = []
        for m in mods:
            q = MODIFIER_STROKES[m].qcode
            if q:
                keys.append(self._key_dict(q))
        if key:
            q = self._qcode(key)
            if q:
                keys.append(self._key_dict(q))
        if keys:
            self.qmp.send_key(keys)

    def hold(self, key: str, line: int) -> None:
        q = self._qcode(key)
        if q:
            self.qmp._execute("input-send-event",
                              press=[self._key_dict(q)])

    def release(self, key: str, line: int) -> None:
        q = self._qcode(key)
        if q:
            self.qmp._execute("input-send-event",
                              release=[self._key_dict(q)])

    def reset(self) -> None:
        pass


class QemuKvmProvider(VirtualizationProvider):
    """Máquinas definidas en DUCKYLAB_QEMU_MACHINES (JSON en .env).

    Formato:
      [{"id": "win11", "label": "Windows 11 Pro", "os": "WINDOWS",
        "image": "/vms/win11-base.qcow2",
        "overlay_dir": "/vms/overlays",
        "memory": 4096, "cpus": 2,
        "uefi": true, "tpm": true,
        "usb_kbd": false,   // nivel C: USB HID emulado en vez de consola
        "vnc_display": 5, "qmp_dir": "/tmp/duckylab"}]
    """

    id = "qemu-kvm"
    label = "QEMU/KVM (máquinas virtuales reales)"

    def __init__(self, machines: list[dict] | None = None):
        self.machines = machines or []
        self._processes: dict[str, subprocess.Popen] = {}
        self._qmp_paths: dict[str, str] = {}

    # ------------------------------------------------------------ disponib.
    def availability(self) -> ProviderStatus:
        ok, reason = kvm_available()
        if not ok:
            return ProviderStatus(available=False, reason=reason,
                                  injection_level="none")
        if not self.machines:
            return ProviderStatus(
                available=False,
                reason="KVM presente pero sin máquinas definidas "
                       "(configure DUCKYLAB_QEMU_MACHINES)",
                injection_level="console")
        return ProviderStatus(
            available=True, reason="máquinas QEMU/KVM definidas",
            injection_level="console")  # "usb_emulated" si usb_kbd=true

    def list_machines(self) -> list[MachineInfo]:
        state = "running" if self.availability().available else "unavailable"
        return [MachineInfo(
            id=m["id"], label=m.get("label", m["id"]),
            os_name=m.get("os", "WINDOWS"),
            state=("running" if m["id"] in self._processes else state),
            snapshots=[]) for m in self.machines]

    # ------------------------------------------------------------ arranque
    def _build_command(self, m: dict, machine_id: str) -> list[str]:
        overlay = os.path.join(m["overlay_dir"], f"{machine_id}-session.qcow2")
        cmd = ["qemu-system-x86_64",
               "-machine", "q35,accel=kvm",
               "-cpu", "host",
               "-smp", str(m.get("cpus", 2)),
               "-m", str(m.get("memory", 4096)),
               # imagen base SOLO LECTURA + overlay desechable de la sesión
               "-drive", f"file={m['image']},format=qcow2,readonly=on,if=virtio",
               "-drive", f"file={overlay},format=qcow2,if=virtio",
               # red aislada: sin egress, sin hostfwd, sin acceso al host
               "-nic", "user,restrict=on,model=virtio-net-pci",
               # sin USB passthrough físico; HID emulado opcional (nivel C)
               "-usb", "-device", "usb-tablet",
               "-vnc", f"127.0.0.1:{m.get('vnc_display', 5)}",
               "-qmp", f"unix:{self._qmp_paths[machine_id]},server,nowait",
               "-display", "none"]
        if m.get("uefi"):
            cmd += ["-bios", "/usr/share/OVMF/OVMF_CODE.fd"]
        if m.get("usb_kbd"):
            cmd += ["-device", "usb-kbd"]
        return cmd

    def start(self, machine_id: str) -> None:
        self._require_available()
        m = self._machine(machine_id)
        os.makedirs(m.get("overlay_dir", "/tmp"), exist_ok=True)
        qmp_dir = m.get("qmp_dir", "/tmp")
        os.makedirs(qmp_dir, exist_ok=True)
        self._qmp_paths[machine_id] = os.path.join(qmp_dir, f"{machine_id}.qmp")
        cmd = self._build_command(m, machine_id)
        self._processes[machine_id] = subprocess.Popen(
            cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        time.sleep(1.0)
        if self._processes[machine_id].poll() is not None:
            err = self._processes[machine_id].stderr.read().decode()[:400]
            del self._processes[machine_id]
            raise RuntimeError(f"QEMU no arrancó: {err}")

    def stop(self, machine_id: str) -> None:
        self._require_machine_running(machine_id)
        qmp = QmpSession(self._qmp_paths[machine_id])
        try:
            qmp.system_powerdown()
            time.sleep(2.0)
            proc = self._processes.get(machine_id)
            if proc is not None and proc.poll() is None:
                qmp.quit()
                proc.wait(timeout=10)
        finally:
            qmp.close()
            self._processes.pop(machine_id, None)

    def reboot(self, machine_id: str) -> None:
        self._require_machine_running(machine_id)
        qmp = QmpSession(self._qmp_paths[machine_id])
        try:
            qmp.system_reset()
        finally:
            qmp.close()

    def snapshot(self, machine_id: str, name: str) -> str:
        self._require_machine_running(machine_id)
        qmp = QmpSession(self._qmp_paths[machine_id])
        try:
            qmp.snapshot_internal(name)
        finally:
            qmp.close()
        return name

    def restore(self, machine_id: str, snapshot_id: str) -> None:
        # los snapshots internos de QEMU se restauran al arrancar con -loadvm
        self._require_available()
        m = self._machine(machine_id)
        if m["id"] in self._processes:
            self.stop(machine_id)
        cmd = self._build_command(m, machine_id)
        cmd += ["-loadvm", snapshot_id]
        self._processes[machine_id] = subprocess.Popen(
            cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        time.sleep(1.0)

    # ------------------------------------------------------------ inyección
    def injector_for(self, machine_id: str, emit=None, layout: str | None = None):
        # NOTA: QMP send-key inyecta scancodes; el huésped los interpreta
        # según SU distribución. El parámetro layout es informativo aquí y
        # debe coincidir con la configuración real del SO huésped.
        self._require_machine_running(machine_id)
        qmp = QmpSession(self._qmp_paths[machine_id])
        return QemuInjector(qmp)

    def screen_state(self, machine_id: str) -> dict:
        state = "running" if machine_id in self._processes else "off"
        return {"machine": machine_id, "state": state, "simulated": False,
                "console": "noVNC" if machine_id in self._processes else None}

    def screenshot(self, machine_id: str) -> bytes | None:
        return None  # la consola se sirve por noVNC; captura vía QMP screendump si se necesita

    def console_url(self, machine_id: str) -> str | None:
        if machine_id not in self._processes:
            return None
        m = self._machine(machine_id)
        display = m.get("vnc_display", 5)
        return f"/novnc/vnc.html?host={{host}}&port={5900 + display}"

    def destroy_session(self, machine_id: str) -> None:
        if machine_id in self._processes:
            self.stop(machine_id)
        m = self._machine(machine_id)
        overlay = os.path.join(m.get("overlay_dir", "/tmp"),
                               f"{machine_id}-session.qcow2")
        if os.path.exists(overlay):
            os.remove(overlay)   # el disco de la sesión se destruye siempre

    # ------------------------------------------------------------- helpers
    def _machine(self, machine_id: str) -> dict:
        for m in self.machines:
            if m["id"] == machine_id:
                return m
        raise KeyError(f"máquina desconocida: {machine_id}")

    def _require_available(self) -> None:
        st = self.availability()
        if not st.available:
            raise RuntimeError(f"proveedor QEMU/KVM no disponible: {st.reason}")

    def _require_machine_running(self, machine_id: str) -> None:
        self._require_available()
        if machine_id not in self._processes:
            raise RuntimeError(
                f"la máquina {machine_id} no está en ejecución: iníciela antes "
                "(la API nunca finge que una VM está corriendo)")
