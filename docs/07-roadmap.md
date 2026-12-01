# Roadmap de mejoras — DuckyLab

**Estado actual:** P0 completo (auditoría + arquitectura + motor + informe), P1 completo (IDE + backend + simulador + pruebas). Este roadmap cubre el P2 del encargo y la ruta de migración al stack Next.js.

## P2 — Expansión (en orden recomendado)

### 1. Conexión a infraestructura real con KVM (mayor impacto, menor coste)
- Aprovisionar host dedicado con VT-x/AMD-V (ver informe P0, ~€150–260/mes).
- Crear imágenes base: Windows 11 (OVMF+swtpm, evaluación 90 días) y Kali XFCE (ISO oficial).
- Definir `DUCKYLAB_QEMU_MACHINES` y ejecutar la suite `tests/test_api.py` en ese host (los tests de VM salen de skip).
- Añadir tests de aislamiento real: sin egress desde la VM, sin acceso al host, restauración de snapshot mid-execution.
- Puente VNC→noVNC (websockify) y botón de captura (`screendump` vía QMP).

### 2. macOS sobre hardware Apple (requisito de licencia)
- Contrato ya definido (`MacOSAppleSiliconProvider`): implementar el agente remoto (FastAPI) sobre Mac mini dedicado con `Virtualization.framework` (VMs macOS en hardware Apple es lo permitido por Apple).
- Coste de referencia: Mac mini M2/M4 dedicado ~$109–149/mes (MacStadium, verificado en búsqueda 2026-12-01) o AWS EC2 `mac2-*` por horas.
- Requisitos: SSH al Mac, agente con el mismo contrato REST/WS, snapshot vía `restore()` de APFS o imágenes pre-armadas.
- **Nunca** ejecutar macOS virtualizado sobre hardware no Apple.

### 3. Multisesión y usuarios
- Autenticación (OAuth2/OIDC o usuarios locales con bcrypt), sesión por usuario con aislamiento de espacios de proyectos.
- Cola de ejecuciones con Redis (ya previsto en arquitectura) y límites por usuario (CPU/RAM/snapshots/duración).
- Pool de VMs pre-arrancadas para reducir el arranque en frío (60–120 s Windows).

### 4. Migración del frontend a Next.js 16 (stack preferido del encargo)
El IDE autocontenido ya define el contrato completo; la migración es mecánica:
1. `create-next-app` + TypeScript + Tailwind 4 + shadcn/ui.
2. Mover el motor JS (`frontend/index.html` → paquete `@duckylab/engine-js`) y las vistas a componentes: `EditorPanel` (Monaco Editor con `monaco-duckyscript` language + providers de completado/hover ya definidos en DATA.commands), `DesktopViewer`, `DebuggerPanel`, `DocsPanel`.
3. Estado con Zustand/Redux sobre el mismo contrato REST/WS (`/api/*`, `/ws/executions/{id}`).
4. Ventajas al migrar: Monaco nativo, historia de edición (VS Code-like), SSR de documentación, i18n.

### 5. Mejoras del debugger
- Watchpoints sobre variables, búsqueda en timeline, exportación de la traza (JSON/CSV).
- Depuración sincronizada con la VM: captura de pantalla automática en cada `bp_hit` (QMP `screendump`).
- «Time-travel» básico: restaurar snapshot + reproducir hasta línea N.

### 6. Biblioteca de payloads educativos ampliada
- Más plantillas por nivel (inicial/intermedio/avanzado) y modo «reto» con verificación automática del resultado en el escritorio simulado.
- Colección comunitaria con revisión ética (solo inocuos; linter que rechaza payloads con comandos peligrosos: DEL, RD, reg add, `rm -rf`, etc.).

### 7. Más perfiles de teclado y fidelidad HID
- Añadir DE, FR, PT-BR, IT (misma fuente xkeyboard-config).
- Nivel C por defecto en VMs (`-device usb-kbd`) y pruebas de comparación consola vs HID.
- Investigación (D): integración con farms de hardware real (Flipper Zero/ Rubber Ducky físico) mediante agente USB local.

### 8. Operación y observabilidad
- Métricas Prometheus (ejecuciones/errores/duración), logs estructurados, alerta de guardias disparadas.
- Backup de PostgreSQL y de imágenes base; política de expiración de snapshots.

## Fuera de alcance deliberado (documentado)
- Exfiltración, keystroke reflection, payloads ofensivos reales: por diseño el motor no implementa EXFIL ni SAVEKEYS y los comandos de dispositivo son no-op.
- Ejecución de payloads fuera de entornos autorizados.
