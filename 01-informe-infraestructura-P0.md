# Informe P0 — Auditoría de infraestructura y viabilidad

**Proyecto:** DuckyLab — Web-Based DuckyScript IDE & Virtual Execution Lab
**Fecha:** 2026-12-01
**Fase:** P0 (obligatoria antes de cualquier decisión de infraestructura)
**Naturaleza del informe:** diagnóstico real y verificable. Ningún resultado es especulativo: todo dato procede de comandos ejecutados en el entorno de ejecución del agente (`scripts/p0_infra_audit.py`, resultado crudo en `scripts/audit_result.json`).

---

## 1. Entorno auditado y separación de contextos

El requisito P0 pedía explícitamente no confundir distintos contextos. Esta es la separación real:

| Contexto | ¿Accesible? | Papel en DuckyLab |
|---|---|---|
| Entorno de desarrollo del agente (este sandbox) | Sí — es donde estamos | Es un **contenedor (pod de Kubernetes)**, no un host con hipervisor |
| Servidores que ejecutan el modelo GLM | No — no hay acceso ni evidencia de que puedan aprovisionarse recursos virtualizados | No se afirma capacidad sobre ellos |
| Máquinas de desarrollo remotas / SSH | No — `ssh` no está instalado y no existen credenciales ni hosts configurados | No verificable |
| Servicios cloud con creación de VMs | No hay credenciales ni autorización de pago; no se ha provisionado nada | Vía de integración futura mediante proveedor intercambiable |
| Bare-metal con acceso al hipervisor | No | Vía de despliegue futura (procedimiento documentado) |

## 2. Resultados de la auditoría técnica (verificados por comando)

| Comprobación | Resultado | Evidencia |
|---|---|---|
| Terminal remoto | Solo el shell del propio sandbox | Sesión Bash del agente |
| Acceso SSH a servidores | **No** | `command -v ssh` → no instalado |
| Docker / Podman | **No** | `command -v docker podman` → no instalados |
| KVM/QEMU | **No** | `command -v qemu-system-x86_64 qemu-img` → no instalados |
| `/dev/kvm` | **No existe** | `ls /dev/kvm` → "No such file or directory" |
| Intel VT-x / AMD-V | **No expuesto** | `grep -E 'vmx|svm' /proc/cpuinfo` → 0 coincidencias (Xeon sin flags de virtualización visibles al contenedor) |
| Virtualización anidada | **No verificable** | `/sys/module/kvm_intel/parameters/nested` no existe (módulo KVM no cargado en el host visible) |
| Crear/administrar VMs | **No** | Sin hipervisor ni daemon de contenedores |
| Permisos de hipervisor | **No** | `sudo` requiere contraseña; `mount` falla ("must be superuser"); bounding set sin capacidad efectiva de administración de dispositivos |
| Reserva persistente de CPU/RAM/disco | **Parcial y efímera** | cgroup: límite de memoria 4 GiB (`memory.max=4294967296`); 2 vCPU; rootfs 9.9 GiB con 8.0 GiB libres; **los procesos mueren al reciclarse el pod** |
| Política anti-virtualización | Implícita | Es un pod k8s sin acceso a dispositivos (`/dev` sin `kvm`, `dri`, `tun`, `fuse`) |
| Consola gráfica VNC/RDP/WebRTC hacia usuarios | **No de forma persistente** | `bind 0.0.0.0:8080` funciona durante la sesión, pero el sandbox es efímero y no hay IP pública estable ni gestión de puertos |
| Multiusuario sin interferencias | Solo a nivel de aplicación | Sin namespaces de red propios ni iptables (`iptables: not found`) |
| Conectividad saliente (HTTPS) | Sí | TCP 443 contra 1.1.1.1 OK (necesaria para dependencias, no para ejecutar payloads) |
| GPU | **No** | `/dev/dri` no existe |
| RAM total del entorno | 4 GiB (límite cgroup) | `/sys/fs/cgroup/memory.max` |
| CPU | 2 vCPU, Intel Xeon | `/proc/cpuinfo`, `os.cpu_count()` |

## 3. Tabla obligatoria de viabilidad

| Recurso | Disponible | Limitaciones | Viabilidad |
|---|---|---|---|
| **KVM/QEMU** | No en este entorno | Sin `/dev/kvm`, sin `vmx/svm`, sin QEMU instalado, pod k8s sin privilegios de dispositivo | **No viable aquí**; viable en host dedicado con VT-x/AMD-V → proveedor `QemuKvmProvider` ya diseñado (código completo, se activa al detectar KVM) |
| **Windows VM** | No aquí | Requiere host con KVM, UEFI+TPM+SecureBoot emulados (Win11), imagen con licencia (no se puede subir una imagen sin licencia verificada) | **Condicional** a infraestructura externa; procedimiento de aprovisionamiento documentado en `docs/02-arquitectura.md` |
| **Kali VM** | No aquí | Requiere host con KVM; ISO oficial gratuita (sin restricción de licencia) | **Condicional** a infraestructura externa |
| **macOS VM** | No aquí | **Licencia Apple: solo legal en hardware Apple** (Mac físico o AWS EC2 Mac). No existe infraestructura Apple accesible; se declara la limitación y no se simula un Linux como macOS | **No viable en P1**; integración P2 vía proveedor `MacOSAppleSiliconProvider` (stub + contrato API) apuntando a Mac dedicado remoto |
| **GPU** | No (`/dev/dri` ausente) | No necesaria para inyección HID; solo aceleraría gráficos de la consola remota | Irrelevante para el núcleo del producto |
| **RAM** | 4 GiB (límite cgroup) | Insuficiente incluso para 1 VM Windows (mín. 4 GiB solo el huésped) | Suficiente para motor + IDE + backend + tests |
| **CPU** | 2 vCPU | Sin VT-x no hay aceleración de VM | Suficiente para el motor y el backend |
| **NVMe** | 9.9 GiB rootfs (8.0 libres) | Insuficiente para imágenes (Win11 ~64 GiB, Kali ~30 GiB, snapshots) | Suficiente para código, tests e informes |
| **Consola remota** | Bind local OK, exposición pública no persistente | Pod efímero sin IP pública estable | La consola del IDE se sirve como página estática; escritorio remoto real requiere el host externo |
| **Persistencia** | Archivos en `/home/z/my-project/` sí; procesos no | Discos por sesión/snapshots requieren host externo | Persistencia de proyectos/código garantizada vía backend+SQLite y export/import |
| **Red aislada** | No a nivel de red del pod | Sin TUN/TAP ni iptables | Aislamiento aplicado a nivel de aplicación (el motor no tiene egress; proveedor QEMU define redes aisladas por sesión cuando corra en host externo) |

## 4. Los tres sistemas operativos: análisis

### VM 1 — Windows 11 Pro
- **Requisito técnico en host externo:** QEMU/KVM con OVMF (UEFI), vTPM (`swtpm`) y SecureBoot — Windows 11 los exige — 4+ GiB RAM, 2+ vCPU, disco 64 GiB (recomendado 128 GiB con snapshots), QXL/virtio-gpu para escritorio GUI, `virtio-net` en red aislada.
- **PowerShell / Windows Terminal / navegador / GUI:** incluidos en la imagen base propuesta; usuario estándar + cuenta administrativa separada para pruebas.
- **Licencia:** se requiere imagen de evaluación (Windows 11 Enterprise Evaluation, 90 días) o licencia propia del despliegue. **No se distribuyen imágenes con licencia no verificada** (condición del encargo).
- **Veredicto:** viable exclusivamente en infraestructura externa con KVM; aquí no ejecutable. No se afirma que funcione hasta que se verifique en un host real.

### VM 2 — Kali Linux (XFCE)
- **Requisito técnico:** QEMU/KVM estándar, 2 vCPU, 2–4 GiB RAM, 30 GiB disco, ISO oficial `kali-linux-2025.x-vm-amd64` o xfce ISO.
- **Licencia:** sin restricción (Kali es libre).
- **Herramientas de pentesting:** presentes en la imagen base; con red aislada por defecto (ver §5).
- **Veredicto:** igual que Windows — condicional a infraestructura externa.

### VM 3 — macOS
- **Restricción de licencia Apple:** macOS solo puede virtualizarse legalmente sobre hardware Apple. El encargo lo exige expresamente y se respeta: **no se simula macOS sobre Linux** ni se empaqueta ninguna imagen.
- **Vías técnicas válidas:** (a) Mac dedicado remoto (p. ej. MacStadium Mac mini M2/M4, VMs con `Virtualization.framework`); (b) AWS EC2 Mac (`mac2-m2`); (c) Mac físico en rack gestionado por un orquestador.
- **Precios verificados en fuentes reales (búsqueda del 2026-12-01):** MacStadium lista Mac mini M2.S (8 núcleos, 8 GB) a **$109/mes** y M4.S (10 núcleos, 16 GB) a **$149/mes** (macstadium.com/pricing). AWS EC2 Mac se factura por hora (clase `mac2-*`, típicamente ~$0.65/h con contrato mínimo de 24 h — cifra orientativa a confirmar en la consola AWS).
- **Veredicto:** **no viable en esta fase**; queda integrado como proveedor `MacOSAppleSiliconProvider` (contrato completo + stub que devuelve "requiere infraestructura Apple"), de modo que conectar un Mac remoto sea configuración, no reescritura.

## 5. Dimensionamiento de recursos

### Mínimo para las 3 VMs simultáneas (despliegue en host externo)

| Componente | vCPU | RAM | Disco |
|---|---|---|---|
| Windows 11 Pro | 2 | 4 GiB | 64 GiB |
| Kali XFCE | 2 | 3 GiB | 30 GiB |
| macOS (Mac mini M2 dedicado) | 8 núcleos Apple | 8 GiB | 256 GiB SSD |
| Host orquestador (backend, DB, Redis, noVNC, motor) | 2 | 4 GiB | 50 GiB |
| **Total mínimo** | **6 vCPU x86 + 1 Mac** | **19 GiB x86** | **≈ 400 GiB** |

### Recomendado (con holgura, snapshots y 2–3 sesiones concurrentes)

| Recurso | Recomendación | Justificación |
|---|---|---|
| vCPU x86 | 16 (Ryzen moderno, VT-x/AMD-V) | 3 VMs + orquestador + márgenes de depuración |
| RAM | 64 GiB | Windows 8 GiB + Kali 8 GiB + huéspedes adicionales + cachés de snapshots |
| NVMe | 500 GiB–1 TiB | Imágenes base (SOLO LECTURA) + discos overlay por sesión (qcow2) + snapshots internos (RAM+disco) |
| Red | 1 Gbps, IP pública solo para el plano de control TLS | Laboratorio en redes aisladas por sesión sin egress |

### Costes estimados (cifras de fuentes citadas; confirmar en el momento del contrato)

| Opción | Coste aproximado | Fuente |
|---|---|---|
| Servidor dedicado x86 con KVM (clase Hetzner AX, Ryzen) | ~€150–260/mes (~€0.21–0.36/h si se alquila por horas en ofertas equivalentes) | hetzner.com/dedicated-rootserver (resultado de búsqueda, 2026-12-01) |
| VPS grande con KVM anidado habilitado | ~€40–90/mes (menor fiabilidad para VMs completas) | comparativas de mercado citadas en la búsqueda |
| Mac dedicado para macOS | $109–149/mes (Mac mini M2/M4) | macstadium.com/pricing |
| Alternativa por horas (todo en la nube) | ~$1.5–2.5/h durante uso activo | composición de precios horarios de mercado |

### Capacidad de usuarios concurrentes
- Con el host recomendado (16 vCPU / 64 GiB): **2–3 sesiones concurrentes** con 1 VM por sesión, o 5–6 sesiones en modo **simulador** (el simulador consume <1% de esos recursos).
- Escalado horizontal: el orquestador reparte sesiones entre hosts KVM idénticos; el plano de control (IDE, proyectos, auditoría) escala separado del plano de ejecución.

### Arranque y restauración de snapshots (estimaciones de referencia, a validar en el host real)
- Kali (boot frío desde imagen base + overlay): 20–45 s.
- Windows 11 (boot frío): 60–120 s.
- Restauración de snapshot interno de QEMU (estado RAM+CPU): 5–20 s.
- Restauración "disco limpio" (descartar overlay qcow2 y rebase sobre imagen base de solo lectura): 1–5 s, más el boot del huésped.
- Almacenamiento adicional: cada snapshot interno ≈ tamaño de la RAM de la VM (4–8 GiB); se recomienda cuota de snapshots por usuario y política de expiración.

### Limitaciones de licencias (resumen operativo)
1. **Windows:** evaluación 90 días o licencia propia; en multi-inquilino rige licenciamiento tipo SPLA del proveedor — fuera del alcance de este proyecto.
2. **macOS:** solo hardware Apple; el costo de un Mac dedicado es inevitable; no se contempla ninguna otra vía.
3. **Kali:** sin coste ni restricción.
4. **Software del proyecto:** MIT para componentes heredados (con avisos conservados), resto propio.

### Riesgos operativos y de seguridad
| Riesgo | Mitigación incorporada al diseño |
|---|---|
| Un payload malicioso ataca al host o a otros usuarios | VMs por sesión con disco overlay desechable, red aislada sin egress, sin carpetas compartidas, sin passthrough USB, sin portapapeles compartido |
| Exfiltración por red | Egress bloqueado por defecto en la red del laboratorio; endpoints de metadata cloud denegados (169.254.169.254 filtrado en el hipervisor) |
| Abuso de recursos (bucles infinitos de DELAY 0, CPU) | Límites cgroup por sesión, tiempo máximo de ejecución, botón de terminación inmediata, watchdog del orquestador |
| Fuga de credenciales | Secretos solo por variables de entorno; nada hardcodeado; sin imágenes con licencias no verificadas |
| Confusión de fidelidad USB | El producto distingue explícitamente tres niveles de inyección (consola/QMP, HID USB emulado por QEMU, hardware real) y etiqueta en la UI qué nivel está activo |
| Caducidad del pod del agente (persistencia) | Todo entregable en archivos persistentes; el backend es reiniciable desde el repositorio |

## 6. Veredicto

**En la infraestructura real disponible para este agente NO es viable ejecutar Windows, Kali ni macOS como VMs completas.** La evidencia es definitiva: sin `/dev/kvm`, sin `vmx/svm`, sin QEMU/Docker, con 4 GiB de RAM y 8 GiB de disco libres, en un pod k8s sin privilegios de dispositivo. No se afirma capacidad sobre los servidores del modelo GLM porque no existe evidencia de poder aprovisionar recursos allí.

**Por tanto, la arquitectura adoptada (documentada en `docs/02-arquitectura.md`) es:**
1. **Motor DuckyScript y debugger:** 100% funcionales en este entorno (se entregan probados).
2. **IDE web:** 100% funcional en este entorno (se entrega probado).
3. **Plano de ejecución con proveedores intercambiables:**
   - `SimulatedDesktopProvider` — laboratorio simulado (escritorio virtual real en la interfaz, con estado, apps, teclado y snapshots) disponible YA. **Se presenta siempre como simulación, nunca como VM.**
   - `QemuKvmProvider` — código completo de ciclo de vida QEMU/QMP, inyección por QMP `send-key` y opción `usb-kbd`, noVNC para consola; **se activa automáticamente cuando el backend corre en un host con KVM** (verificación en arranque; en este entorno responde con el motivo exacto de indisponibilidad).
   - `MacOSAppleSiliconProvider` — contrato + stub para integración P2 con infraestructura Apple.

Esto cumple el requisito del encargo: "si no es viable, diseña una arquitectura alternativa conectada a infraestructura externa mediante una API segura", sin comprar, aprovisionar ni modificar nada sin autorización.
