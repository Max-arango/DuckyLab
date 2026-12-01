# DuckyLab — Arquitectura

**Versión:** 1.0 (2026-12-01) · **Estado:** implementada en el repositorio según lo indicado en cada sección

## 1. Principios

1. **Separación estricta de 6 capas** (requisito del encargo): aplicación web, motor del lenguaje, servicio de ejecución, orquestador de VMs, servicio de escritorios remotos, persistencia y auditoría.
2. **El proveedor de virtualización es intercambiable**: ni el frontend ni el motor DuckyScript conocen QEMU, MacStadium o el simulador. Todo pasa por el contrato `VirtualizationProvider` (§4).
3. **Honestidad de fidelidad**: la UI etiqueta siempre el nivel de inyección real (§5) y nunca presenta el simulador como una VM.
4. **Seguridad por defecto**: sin egress, sin dispositivos, sin compartición; sesiones destruyables individualmente (ver `docs/03-seguridad.md`).

## 2. Vista general

```
┌────────────────────────────────────────────────────────────────────┐
│ 1. APLICACIÓN WEB (frontend/index.html — IDE autocontenido)        │
│    Editor · Debugger UI · Documentación · Escritorio simulado      │
│    (migra a Next.js/React/Monaco con el mismo contrato API, §8)    │
└──────────────┬─────────────────────────────────────────────────────┘
               │ REST + WebSocket (JSON)
┌──────────────▼─────────────────────────────────────────────────────┐
│ 2. BACKEND (backend/duckylab_backend — FastAPI)                    │
│    ├── API REST proyectos/ejecuciones/VMs                          │
│    ├── WebSocket eventos de ejecución en tiempo real               │
│    └── Motor DuckyScript (capa 3)                                  │
│ 3. MOTOR DUCKYSCRIPT (engine/duckylab_engine — Python puro)        │
│    Lexer → Parser → AST → Intérprete + Validador + Debugger        │
│    Perfiles de teclado EN-US / ES-ES / ES-419 (HID usages)         │
└──────────────┬─────────────────────────────────────────────────────┘
               │ eventos de keystroke/instrucción (sink)
┌──────────────▼─────────────────────────────────────────────────────┐
│ 4. SERVICIO DE EJECUCIÓN + ORQUESTADOR DE VMs (providers/)         │
│    VirtualizationProvider ABC                                      │
│    ├── SimulatedDesktopProvider (disponible aquí)                  │
│    ├── QemuKvmProvider (host con /dev/kvm; QMP + noVNC)            │
│    └── MacOSAppleSiliconProvider (infraestructura Apple, P2)       │
│ 5. ESCRITORIOS REMOTOS: noVNC (websockets) sobre QEMU VNC          │
│    (Guacamole opcional; contrato ws igual para ambos)              │
└──────────────┬─────────────────────────────────────────────────────┘
┌──────────────▼─────────────────────────────────────────────────────┐
│ 6. PERSISTENCIA Y AUDITORÍA: SQLite (dev) / PostgreSQL (prod),     │
│    historial de ejecuciones + eventos + snapshots + auditoría      │
└─────────────────────────────────────────────────────────────────────┘
```

## 3. Motor DuckyScript (independiente del resto)

Paquete Python puro (`engine/duckylab_engine`) sin dependencias externas: importable por el backend, por CLI o por cualquier consumidor.

- `lexer.py` — tokenización con línea y columna exactas.
- `parser.py` — gramática DS3 (IF/THEN/ELSE/ELSE IF/END_IF, WHILE/END_WHILE, FUNCTION/END_FUNCTION, VAR, DEFINE, STRING blocks, combos de modificadores) → AST en `ast_nodes.py`.
- `interpreter.py` — semántica de ejecución con: enteros sin signo de 16 bits (0–65535, como exige DS3), variables globales `$…`, internas `$_…`, RANDOM_*, STOP/RESTART_PAYLOAD, HOLD/RELEASE, timing real de DELAY.
- `debugger.py` — controlador de depuración: breakpoints por línea, step into/over/out, pausa/reanudación, timeline con tiempo por instrucción.
- `keyboard.py` — perfiles de teclado: distinción entre **carácter lógico** (lo que STRING quiere escribir), **tecla física** (scancode HID USB usage) y **distribución** (EN-US, ES-ES, ES-419), incluida la producción de AltGr (CTRL+ALT en PC) cuando la distribución lo exige.
- `validator.py` — errores con archivo, línea, columna y causa; advertencias (p. ej. DELAY < 20 ms, comandos de dispositivo sin efecto en entorno virtual).
- `command_registry.py` — matriz de comandos (nombre, sintaxis, versión, descripción, ejemplo, resultado esperado, estado) — única fuente de verdad para el validador, el autocompletado del IDE y `docs/04-duckyscript-soporte.md`.

## 4. Contrato de proveedores (`providers/base.py`)

Todo proveedor implementa la misma interfaz; el frontend y el motor no cambian al sustituirlo:

```python
class VirtualizationProvider(ABC):
    id: str                     # "simulator" | "qemu-kvm" | "macos-apple"
    label: str                  # texto visible en UI
    def availability(self) -> ProviderStatus   # disponible/indisponible + motivo exacto
    def list_machines(self) -> list[MachineInfo]
    def start(self, machine_id) / stop / reboot
    def snapshot(self, machine_id, name) / restore(self, machine_id, snapshot_id)
    def keystroke(self, machine_id, KeystrokeEvent) -> None   # inyección
    def screenshot(self, machine_id) -> bytes | None
    def console_url(self, machine_id) -> str | None           # noVNC/Guacamole
    def exec_payload(self, machine_id, payload_events, debug_ctl) -> None
    def destroy_session(self, machine_id) -> None
```

- `QemuKvmProvider`: genera comandos `qemu-system-x86_64` con OVMF/swtpm para Win11, red aislada por sesión (`-nic user,restrict=on` sin hostfwd), disco base de solo lectura + overlay qcow2 por sesión, snapshots internos, socket QMP por máquina; inyección de teclado por QMP `send-key` / `input-send-event`; consola VNC puenteada a noVNC. Verifica `/dev/kvm` al instanciar; si no existe devuelve `ProviderStatus(available=False, reason=…)` — nunca finge estar corriendo.
- `SimulatedDesktopProvider`: escritorio simulado con estado real (ventanas, apps, foco, teclado con distribución, lock-keys, snapshots). Ejecuta el mismo motor y emite los mismos eventos que un proveedor de VM; disponible en cualquier host.
- `MacOSAppleSiliconProvider`: stub que declara el requisito de hardware Apple y expone el mismo contrato; P2 (ver roadmap).

## 5. Niveles de fidelidad de inyección (declaración explícita)

| Nivel | Mecanismo | ¿Qué es? | ¿Dónde está disponible? |
|---|---|---|---|
| A. Simulación | Motor + escritorio simulado (canvas) | Reproducción visual y temporal del comportamiento del teclado; **no es un sistema operativo real** | Aquí y en todo despliegue |
| B. Consola de VM | QMP `send-key` / eventos VNC | El huésped real recibe teclas, pero por la consola virtual, no por un dispositivo USB físico | Host con KVM |
| C. USB HID emulado | `-device usb-kbd` de QEMU | El huésped ve un teclado USB (consumes/leds/scancodes), pero sigue siendo un dispositivo emulado del hipervisor | Host con KVM (opción configurable) |
| D. Hardware real | Rubber Ducky/Flipper físico en farm de dispositivos | Fidelidad USB completa | Fuera de alcance (roadmap) |

La UI muestra el nivel activo; el backend lo reporta por API. **Nunca se afirma fidelidad USB física cuando solo se envían eventos de consola.**

## 6. Contrato de eventos de ejecución (frontend ↔ backend)

Eventos JSON sobre WebSocket `/ws/executions/{id}` (idénticos si la ejecución corre en el motor JS del frontend o en el backend):

```json
{"t":"statement_start","line":12,"stmt":"STRING","ts":123.45}
{"t":"keystroke","char":"a","key":"KEY_A","mods":["NONE"],"hid":4,"layout":"es-es","line":12}
{"t":"bp_hit","line":12,"vars":{"$I":"5"}}
{"t":"log","level":"warn","msg":"ATTACKMODE es específico de dispositivo: sin efecto en entorno virtual","line":3}
{"t":"error","line":7,"col":1,"code":"DUCKY-1012","msg":"WHILE sin END_WHILE"}
{"t":"screen","ops":[…ops de escritorio simulado…]}
{"t":"statement_end","line":12,"elapsed_ms":34.2}
```

## 7. Modelo de datos (persistencia)

| Tabla | Campos principales |
|---|---|
| projects | id, name, description, target_os, layout, created_at, updated_at |
| project_versions | id, project_id, version_no, code, message, created_at |
| executions | id, project_id, payload_name, language_version, target_os, provider, layout, started_at, duration_ms, result, error, breakpoints |
| execution_events | id, execution_id, seq, t, payload(JSON) |
| audit_log | id, ts, actor, action, target, detail |

SQLite por defecto (`DUCKYLAB_DB=sqlite:///…`); PostgreSQL en producción cambiando la URL — el esquema es SQL estándar.

## 8. Migración a Next.js (stack solicitado en el encargo)

El IDE se entrega como **página estática autocontenida** (limitación documentada del entorno de este agente: sin build de Node). El contrato REST/WS (§6) y el modelo de datos (§7) son ya la interfaz que consumiría un cliente Next.js 16 + React + TypeScript + Tailwind; el motor JS embebido en el IDE es el mismo módulo que un frontend Next.js importaría como paquete. Pasos de migración documentados en `docs/07-roadmap.md`.

## 9. Despliegue (procedimiento)

1. **Aquí/ya (sin VMs):** `python -m venv && pip install -r backend/requirements.txt && uvicorn duckylab_backend.main:app --port 8080` → sirve el IDE en `/` y la API en `/api`.
2. **Host con KVM:** instalar `qemu-system-x86 qemu-utils swtpm ovmf novnc websockify`, crear imágenes base (Win11 con OVMF+TPM, Kali ISO), definir `DUCKYLAB_QEMU_*` en `.env` (ver `.env.example`), ejecutar el backend — `QemuKvmProvider` aparece disponible y las VMs se administran por la misma API/UI.
3. **macOS (P2):** Mac dedicado remoto con agente que implemente el mismo contrato (HTTP/WS), apuntando `DUCKYLAB_MACOS_AGENT_URL` al agente.
4. **Producción:** backend tras proxy TLS, DB PostgreSQL, Redis opcional para colas, Guacamole/noVNC solo en la red interna, nunca expuestos directamente a Internet (requisito del encargo).

## 10. No hay canal host←payload

El motor no tiene operaciones de archivo/red/COM; su única salida son eventos de keystroke dirigidos a la máquina seleccionada. El proveedor recibe keystrokes solo para la `machine_id` elegida en la UI; no existe ruta de código desde un payload hacia el host (verificado por revisión de superficie de API en `docs/03-seguridad.md`).
