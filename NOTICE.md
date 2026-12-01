# Atribuciones y avisos de terceros

## taibhse-designs/DuckyEmulator (proyecto original referenciado)
- Repositorio: https://github.com/taibhse-designs/DuckyEmulator
- Licencia: MIT
- **Aviso:** DuckyLab NO reutiliza su código fuente. Se cita como referencia
  conceptual (objetivo del producto: escribir y probar payloads sin hardware)
  conforme a su licencia MIT. Si en el futuro se reutilizase código del
  proyecto, deberán conservarse sus avisos de copyright y licencia aquí.

## jesusninoc — Hak5 USB Rubber Ducky Simulator
- https://www.jesusninoc.com/12/27/hak5-usb-rubber-ducky-simulator/
- Referencia conceptual citada por el encargo; sin reutilización de código.

## Hak5 / DuckyScript
- La especificación DuckyScript se documenta públicamente por Hak5
  (https://documentation.hak5.org — Quick Reference, consultada 2026-12-01).
- "DuckyScript", "USB Rubber Ducky" y "Hak5" son marcas de Hak5, Inc.
- DuckyLab no reproduce marcas, logotipos ni elementos visuales protegidos;
  la implementación del lenguaje es original y se cita la documentación
  como fuente normativa. Hak5 no patrocina ni aprueba este proyecto.

## xkeyboard-config (freedesktop.org)
- Las tablas de distribución de teclado de DuckyLab (EN-US, ES-ES, ES-419)
  derivan de los archivos symbols de xkeyboard-config
  (https://www.freedesktop.org/wiki/Software/XKeyboardConfig/), distribuida
  bajo licencia estilo MIT/X11. Los datos derivados se identifican en
  engine/duckylab_engine/keyboard.py y frontend/index.html (sección DATA).

## Componentes de tiempo de ejecución (no incluidos en el repositorio)
- FastAPI, uvicorn, pydantic, httpx, pytest — MIT/BSD según proyecto.
- QEMU (GPLv2) y noVNC/websockify (MPL 2.0 / BSD) solo se requieren en el
  despliegue con VMs reales y no se distribuyen con este código.
