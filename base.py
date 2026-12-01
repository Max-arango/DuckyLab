"""Contrato de proveedores de virtualización de DuckyLab.

Toda la interfaz de usuario y el motor DuckyScript dependen SOLO de esta
abstracción: sustituir el proveedor (simulador, QEMU/KVM, Apple, agentes
remotos) no exige reescribir el frontend ni el motor.
"""
from __future__ import annotations

import os
from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass
class ProviderStatus:
    available: bool
    reason: str = ""            # motivo exacto si no está disponible
    injection_level: str = "none"
    # "simulation" | "console" (QMP/VNC) | "usb_emulated" (usb-kbd) | "hardware"


@dataclass
class MachineInfo:
    id: str
    label: str
    os_name: str                # WINDOWS / LINUX / MACOS
    state: str                  # off / running / paused / unavailable
    snapshots: list = field(default_factory=list)


class VirtualizationProvider(ABC):
    """Ciclo de vida de máquinas + inyección de teclado + consola."""

    id: str = "abstract"
    label: str = "abstract"

    @abstractmethod
    def availability(self) -> ProviderStatus: ...

    @abstractmethod
    def list_machines(self) -> list[MachineInfo]: ...

    @abstractmethod
    def start(self, machine_id: str) -> None: ...

    @abstractmethod
    def stop(self, machine_id: str) -> None: ...

    @abstractmethod
    def reboot(self, machine_id: str) -> None: ...

    @abstractmethod
    def snapshot(self, machine_id: str, name: str) -> str: ...

    @abstractmethod
    def restore(self, machine_id: str, snapshot_id: str) -> None: ...

    @abstractmethod
    def injector_for(self, machine_id: str, emit=None, layout: str | None = None):
        """Devuelve un ``duckylab_engine.Injector`` para esta máquina.

        ``layout`` configura la distribución del huésped cuando el proveedor
        la controla (simulador); en VMs reales el huésped decide según su
        configuración del sistema operativo."""

    @abstractmethod
    def screen_state(self, machine_id: str) -> dict:
        """Estado de pantalla actual (ops para el visor del IDE)."""

    def screenshot(self, machine_id: str) -> bytes | None:
        return None

    def console_url(self, machine_id: str) -> str | None:
        """URL de consola remota (noVNC/Guacamole) si existe."""
        return None

    def destroy_session(self, machine_id: str) -> None:
        pass


def kvm_available() -> tuple[bool, str]:
    """Comprobación honesta de KVM: dispositivo + bit de virtualización."""
    if not os.path.exists("/dev/kvm"):
        return False, "/dev/kvm no existe (el hipervisor no está accesible)"
    try:
        with open("/proc/cpuinfo") as f:
            info = f.read()
        if "vmx" not in info and "svm" not in info:
            return False, "CPU sin flags vmx/svm expuestos al contenedor"
    except OSError:
        pass
    try:
        fd = os.open("/dev/kvm", os.O_RDWR)
        os.close(fd)
    except OSError as e:
        return False, f"sin permiso de lectura/escritura en /dev/kvm: {e}"
    return True, "KVM disponible"
