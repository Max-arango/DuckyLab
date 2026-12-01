# Informe de seguridad — DuckyLab

**Fecha:** 2026-12-01 · **Alcance:** modelo de amenazas del laboratorio, controles implementados y verificados, limitaciones honestas.

## 1. Modelo de amenazas

| Amenaza | Vector | Control |
|---|---|---|
| Fuga del laboratorio hacia el equipo del usuario | El IDE se ejecuta en el navegador del usuario | Los payloads NO se ejecutan en el navegador del usuario contra su equipo: el motor inyecta teclado únicamente en el escritorio simulado interno (estado en memoria) o, vía backend, en VMs. No existe acceso a `document.execCommand`, portapapeles ni dispositivos del usuario. |
| Uso del laboratorio para atacar terceros | Payload malicioso en una VM con red | Red del huésped aislada sin egress (`qemu -nic user,restrict=on`, sin hostfwd), sin acceso a la red del host, endpoints de metadata cloud denegables, tiempo máximo de ejecución y terminación inmediata. |
| Escape de la VM al host | QEMU, carpetas compartidas, USB | Sin `-virtfs`/9p, sin passthrough USB físico (solo `usb-tablet`/`usb-kbd` emulados), imagen base de solo lectura, overlay qcow2 destruido al terminar la sesión, snapshots por usuario. |
| Ejecución accidental en el host | Canal payload→host | El motor DuckyScript no tiene operaciones de sistema de archivos, red ni procesos: su única salida son eventos de keystroke dirigidos a la `machine_id` seleccionada (revisión de superficie en §4). |
| Consumo abusivo de recursos | Bucles infinitos, muchas sesiones | Guardias del motor (WHILE ≤ 100.000 iteraciones, recursión ≤ 100, RESTART ≤ 5), límites de CPU/RAM por VM en el comando QEMU, tiempo máximo por ejecución (env `DUCKYLAB_MAX_EXEC_SECONDS`), longitud máxima de payload (`DUCKYLAB_MAX_CODE`). |
| Acceso no autorizado a la API | Backend expuesto | Autenticación opcional por `X-API-Key` (activa al definir `DUCKYLAB_API_KEY`); recomendación de no exponer jamás la administración a Internet (requisito del encargo, respetado por diseño). |
| Fuga de secretos | Credenciales en código | Ninguna credencial hardcodeada; toda la configuración por variables de entorno (`.env.example` documentado). El agente no imprime ni almacena secretos. |
| Confusión de fidelidad | "Simulador" presentado como VM | Prohibición explícita: la UI etiqueta el nivel de inyección (SIMULADO / consola / USB emulado) y el backend informa indisponibilidad con motivo exacto. Los tests verifican que ninguna máquina aparezca como "running" sin evidencia. |

## 2. Aislamiento por sesión (requisitos del encargo → estado)

| Requisito | Estado |
|---|---|
| VMs aisladas entre sí | Implementado por diseño en QemuKvmProvider (una red de usuario aislada por sesión; no hay puente entre máquinas). No verificable aquí por falta de KVM — documentado en P0. |
| Sin acceso host←huésped | `-nic user,restrict=on` sin hostfwd; sin virtfs. |
| Sin carpetas compartidas | No se generan flags de compartición; overlay por sesión. |
| Sin portapapeles compartido | El simulador no sincroniza portapapeles; en QEMU la VNC no comparte portapapeles y la consola noVNC se sirve sin扩展 de clipboard (documentado). |
| Sin passthrough USB físico | Sí (ningún `-device usb-host`). |
| Sin dispositivos del usuario | Sí (el IDE no accede a dispositivos; sin WebUSB/WebSerial). |
| Sin conexión directa a redes públicas | Egress del laboratorio bloqueado por defecto. |
| Sin acceso a metadata cloud (169.254.169.254) | Procedimiento documentado para el host de despliegue (regla de filtrado en el hipervisor); en este entorno el pod no dispone de ese endpoint accesible. |
| Red interna aislada de laboratorios | Diseñada por proveedor; laboratorios de red simulados quedan como mejora (roadmap). |
| Snapshots restaurables | Implementado y probado (simulador; QEMU vía snapshot interno QMP). |
| Imágenes base de solo lectura | `readonly=on` en la imagen base del comando QEMU. |
| Discos temporales por sesión | Overlay qcow2 por sesión, destruido en `destroy_session`. |
| Límites de CPU/RAM/almacenamiento | Flags del comando QEMU (`-smp`, `-m`) + guardias del motor; cuota por despliegue documentada. |
| Tiempo máximo de ejecución | `DUCKYLAB_MAX_EXEC_SECONDS` + botón de terminación inmediata (■). |
| Registro de ejecución y auditoría | Tablas `executions`, `execution_events`, `audit_log` (SQLite/PostgreSQL). |
| Separación entre usuarios | Modo monousuario local; multiusuario con auth en roadmap (P2) — declarado honestamente. |
| Protección de credenciales | Solo variables de entorno; sin secretos en el repositorio. |

## 3. Superficie de API del motor (revisión)

El intérprete (`engine/duckylab_engine/interpreter.py`) produce exactamente estas operaciones, y ninguna otra:

1. `injector.keystroke(stroke, line)` — pulsación física hacia la máquina destino.
2. `injector.combo(mods, key, line)` / `hold` / `release` / `reset`.
3. eventos al `sink` (JSON, en memoria/persistencia).

No hay `os`, `subprocess`, `socket`, `open` ni llamadas de red en el motor. El proveedor QEMU construye comandos QMP solo contra el socket UNIX de la máquina destino (`self._qmp_paths[machine_id]`), que se crea al arrancar esa máquina concreta.

## 4. Qué NO está verificado (honestidad)

- Aislamiento real de red entre VMs QEMU: requiere host con KVM; queda pendiente de verificación práctica (P1 de despliegue).
- Multiusuario fuerte: la edición actual no incluye cuentas ni aislamiento por usuario en el backend; el encargo lo admite como evolución (P2) y se declara.
- El backend monousuario sirve el IDE sin TLS: desplegar siempre detrás de un proxy TLS (procedimiento en `docs/02-arquitectura.md` §9).

## 5. Recomendaciones de despliegue seguro

1. Ejecutar el backend en red interna; exponer solo el IDE tras autenticación (proxy + TLS).
2. Activar `DUCKYLAB_API_KEY` siempre que el backend no esté en localhost.
3. Dedicar un usuario/grupo sin privilegios para los procesos QEMU.
4. Cuota de snapshots y limpieza programada de overlays (`destroy_session` tras cada ejecución con `DUCKYLAB_AUTO_DESTROY=1`, roadmap).
5. Conservar la cadena de auditoría en PostgreSQL con acceso restringido.
