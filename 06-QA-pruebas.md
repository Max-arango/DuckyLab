# Informe de pruebas y QA — DuckyLab

**Fecha:** 2026-12-01 · **Regla del encargo:** «No declares una característica terminada solo porque compiló». Este informe separa **lo realmente ejecutado** (con resultado verificable) de **lo pendiente**.

## 1. Resumen ejecutado

| Suite | Fichero | Tests | Resultado |
|---|---|---|---|
| Motor · lexer | `tests/test_lexer.py` | 6 | ✅ 6/6 |
| Motor · parser | `tests/test_parser.py` | 18 | ✅ 18/18 |
| Motor · intérprete | `tests/test_interpreter.py` | 27 | ✅ 27/27 |
| Motor · teclados | `tests/test_keyboard.py` | 17 | ✅ 17/17 |
| Motor · debugger | `tests/test_debugger.py` | 8 | ✅ 8/8 |
| Motor · compatibilidad + validador | `tests/test_compat.py` | 11 | ✅ 11/11 |
| Backend · API E2E | `tests/test_api.py` | 15 | ✅ 15/15 |
| **Total pytest** | | **102** | ✅ **102/102** |

Comando de reproducción: `python3 -m pytest tests/ -q` (desde la raíz del repositorio; requiere `pip install -r backend/requirements.txt`).

Pruebas del navegador (agent-browser, Chromium headless): carga del IDE sin errores de consola, ejecución del payload por defecto (texto correcto en el notepad simulado), plantilla 01 (GUI+R → Ejecutar → notepad → texto), caracteres españoles `ñ@~á` con ES-ES (composición de teclas muertas correcta), breakpoint en línea 2 → PAUSADO antes de ejecutarla → paso → reanudar → completado, error de sintaxis mostrado con línea y mensaje, lista de VMs honesta (SIMULADO/NO DISPONIBLE), historial de ejecuciones, modo API contra backend real (REST+WS, persistencia), responsive 375px sin scroll horizontal de página y capturas a 1280/1440px.

## 2. Cobertura por requisito del encargo

### Motor
| Prueba | Ejecutada | Resultado |
|---|---|---|
| Lexer: tokens, línea/columna, errores | ✅ pytest | OK |
| Parser: STRING/STRINGLN + bloques, DELAY, combos, IF/ELSE IF/ELSE, WHILE, FUNCTION/RETURN, VAR, DEFINE, REPEAT, WAIT_*, DEVICE_* | ✅ pytest | OK |
| Validación: errores con línea/col/código, advertencias DELAY<20, device-only, variable no asignada, sugerencias | ✅ pytest | OK |
| Compatibilidad 1.0: payload clásico (REM/DELAY/STRING/GUI/ENTER/REPEAT) corre sin cambios | ✅ pytest | OK |
| Compatibilidad 3.0: variables 16 bits con envolvimiento, WHILE/IF, funciones | ✅ pytest | OK |
| Teclados: EN-US/ES-ES/ES-419, ñ/@/#/~ según distribución, teclas muertas (á/ü), UNMAPPED honesto (ñ y apóstrofo ausentes), teclas especiales (scancodes HID, qcodes QEMU) | ✅ pytest (17) | OK |
| Debugger: breakpoint pausa ANTES de la línea, step into/over/out, pausa/reanudar, stop en bucle infinito, stop en breakpoint, timeline con tiempo por instrucción | ✅ pytest (8) | OK |
| Errores: variable no declarada, división por cero, variable interna de solo lectura, guardia de bucle | ✅ pytest | OK |

### Infraestructura
| Prueba | Ejecutada | Resultado |
|---|---|---|
| Detección honesta de KVM | ✅ pytest (`test_audit_reports_honest_kvm_unavailability`) | OK — informa motivo exacto |
| Ciclo de vida QEMU (crear/arrancar/apagar/snapshot/restaurar) | ⏳ **PENDIENTE** — no hay `/dev/kvm` en este entorno; el código del proveedor está escrito y las máquinas nunca aparecen como «running» sin evidencia (test `test_vms_never_fake_running`) | Pendiente de host con KVM |
| Aislamiento de red real entre VMs | ⏳ PENDIENTE — diseñado (`restrict=on`), no verificable sin hipervisor | Pendiente |
| Terminación de sesión | ✅ simulador (`destroy_session` + reset); ⏳ VM real | Parcial |
| Snapshot/restauración | ✅ simulador E2E (`test_e2e_snapshot_and_restore`); ⏳ VM real | Parcial |

### Aplicación
| Prueba | Ejecutada | Resultado |
|---|---|---|
| Editor: resaltado, numeración, breakpoints por clic, autocompletado, tooltip, errores | ✅ navegador | OK |
| Ejecución E2E «escribir texto en una app de notas» | ✅ pytest E2E + navegador | OK |
| «Abrir aplicación por atajo» (GUI r → notepad) | ✅ pytest E2E + navegador | OK |
| Uso de modificadores (HOLD SHIFT → mayúsculas; CTRL+ALT+DELETE) | ✅ pytest E2E + navegador | OK |
| Delays (evento, escala, mínimo oficial) | ✅ pytest + navegador | OK |
| Errores sintácticos bloqueando ejecución (HTTP 422 + línea/col) | ✅ pytest E2E + navegador | OK |
| Breakpoints con pausa/reanudación vía API y UI | ✅ pytest E2E + navegador | OK |
| Ejecución interrumpida (stop sobre bucle infinito) | ✅ pytest E2E | OK |
| Restauración de la VM (snapshot/restore) | ✅ simulador; ⏳ VM real | Parcial |
| Diferencias de distribución de teclado E2E (ñ@ en ES-ES; unmapped en EN-US) | ✅ pytest E2E + navegador | OK |
| Persistencia de proyectos (crear/editar/duplicar/versiones/borrar) | ✅ pytest E2E + localStorage | OK |
| Historial de ejecuciones con metadatos completos | ✅ pytest E2E | OK |
| Multiusuario real | ⏳ PENDIENTE — monousuario declarado (roadmap P2) | Pendiente |
| Consola remota de VM (noVNC) en vivo | ⏳ PENDIENTE — requiere host con KVM | Pendiente |

## 3. Criterios de aceptación verificados

- «No dejes botones visuales sin funcionalidad»: los botones del IDE ejecutan acciones reales (verificado en navegador); los botones de VM no disponibles están **deshabilitados con el motivo** en el tooltip.
- «No simules que una VM está ejecutándose si no lo está»: test dedicado `test_vms_never_fake_running` + `test_audit_reports_honest_kvm_unavailability`.
- «No sustituyas VMs por contenedores y las presentes como equivalentes»: el proveedor simulado está etiquetado SIMULADO en UI, API y tests; `injection_level=simulation`.
- «Los errores señalan archivo, línea, columna y causa»: verificado en tests (p. ej. `DUCKY-S010` línea 1, `DUCKY-R001` línea 3).
- «Cada ejecución guarda payload/lenguaje/SO/perfil/fecha/duración/resultado/errores»: verificado por `test_execution_history_recorded`.

## 4. Pendiente (con condición para ejecutarse)

1. Ciclo de vida completo QEMU y consola noVNC → **requiere host con `/dev/kvm`**; el proveedor ya valida KVM al instanciar y los tests de VM reales se añadirán con `pytest -k qemu` marcados como skip sin KVM.
2. Aislamiento de red entre sesiones → igual condición.
3. macOS → requiere infraestructura Apple (P2, contrato ya definido).
4. Multiusuario con cuentas → P2.
5. Fuzzing del parser y pruebas de carga del backend → P2 (hoy hay límites configurables de longitud y tiempo).
