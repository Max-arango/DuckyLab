"""Proveedor macOS sobre infraestructura Apple (P2 — integración preparada).

RESTRICCIÓN DE LICENCIA Apple: macOS solo puede virtualizarse legalmente
sobre hardware Apple. Este stub declara el contrato completo y el motivo
de indisponibilidad; la integración real (P2) consiste en un agente remoto
que implemente el mismo contrato sobre un Mac dedicado
(Mac mini M2/M4, Virtualization.framework) o AWS EC2 Mac.

NO se simula macOS sobre Linux y no se empaquetan imágenes.
"""
from __future__ import annotations

import os

import httpx

from .base import MachineInfo, ProviderStatus, VirtualizationProvider


class MacOSAppleSiliconProvider(VirtualizationProvider):
    id = "macos-apple"
    label = "macOS sobre hardware Apple (P2)"

    def __init__(self, agent_url: str | None = None, token: str | None = None):
        self.agent_url = agent_url or os.environ.get("DUCKYLAB_MACOS_AGENT_URL")
        self.token = token or os.environ.get("DUCKYLAB_MACOS_AGENT_TOKEN")

    def _agent_call(self, path: str, method: str = "GET", **kw):
        if not self.agent_url:
            raise RuntimeError("sin agente macOS configurado")
        headers = {"Authorization": f"Bearer {self.token}"} if self.token else {}
        resp = httpx.request(method, self.agent_url.rstrip("/") + path,
                             headers=headers, timeout=10.0, **kw)
        resp.raise_for_status()
        return resp.json()

    def availability(self) -> ProviderStatus:
        if not self.agent_url:
            return ProviderStatus(
                available=False,
                reason="requiere infraestructura Apple real (licencia Apple: "
                       "solo macOS sobre hardware Apple). Conecte un Mac "
                       "dedicado remoto mediante DUCKYLAB_MACOS_AGENT_URL "
                       "(integración P2). No se simula macOS sobre Linux.",
                injection_level="none")
        try:
            info = self._agent_call("/health")
        except Exception as e:  # noqa: BLE001
            return ProviderStatus(available=False,
                                  reason=f"agente Apple inaccesible: {e}",
                                  injection_level="none")
        return ProviderStatus(
            available=bool(info.get("available")),
            reason=str(info.get("reason", "")),
            injection_level="console")

    def list_machines(self) -> list[MachineInfo]:
        st = self.availability()
        if not st.available:
            return [MachineInfo(id="mac-apple", label="Mac dedicado (requerido)",
                                os_name="MACOS", state="unavailable")]
        try:
            data = self._agent_call("/machines")
            return [MachineInfo(**m) for m in data["machines"]]
        except Exception:  # noqa: BLE001
            return []

    def start(self, machine_id: str) -> None:
        self._agent_call(f"/machines/{machine_id}/start", "POST")

    def stop(self, machine_id: str) -> None:
        self._agent_call(f"/machines/{machine_id}/stop", "POST")

    def reboot(self, machine_id: str) -> None:
        self._agent_call(f"/machines/{machine_id}/reboot", "POST")

    def snapshot(self, machine_id: str, name: str) -> str:
        return self._agent_call(f"/machines/{machine_id}/snapshot", "POST",
                                json={"name": name})["snapshot_id"]

    def restore(self, machine_id: str, snapshot_id: str) -> None:
        self._agent_call(f"/machines/{machine_id}/restore", "POST",
                         json={"snapshot_id": snapshot_id})

    def injector_for(self, machine_id: str, emit=None):
        raise RuntimeError(
            "la inyección en macOS se realiza por el agente Apple (P2); "
            "conéctelo en DUCKYLAB_MACOS_AGENT_URL")

    def screen_state(self, machine_id: str) -> dict:
        return self._agent_call(f"/machines/{machine_id}/screen")

    def console_url(self, machine_id: str) -> str | None:
        st = self.availability()
        if not st.available:
            return None
        return self._agent_call(f"/machines/{machine_id}/console").get("url")

    def destroy_session(self, machine_id: str) -> None:
        try:
            self._agent_call(f"/machines/{machine_id}/destroy", "POST")
        except Exception:  # noqa: BLE001
            pass
