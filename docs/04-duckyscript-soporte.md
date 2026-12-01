# Soporte de DuckyScript en DuckyLab — matriz de comandos

**Fuente:** especificación pública oficial de Hak5 (documentation.hak5.org,
*DuckyScript Quick Reference*, consultada el 2026-12-01). Esta matriz es la
única fuente de verdad del motor (`engine/duckylab_engine/command_registry.py`),
del autocompletado y de los tooltips del IDE. **Nada se inventa**: lo que no
aparece en la referencia oficial o no está implementado queda en estado
«pendiente» y el validador no lo acepta como soportado.

Estados: ✅ Implementado · 🟡 Implementado (semántica de entorno virtual) · 🟠 Aceptado, no-op en entorno virtual (específico de dispositivo) · ⏳ Pendiente — NO implementado (no se inventa soporte)

Resumen: 48 implemented, 5 simulated, 8 device_only, 2 pending

## texto

| Comando | Sintaxis | Versión | Estado | Descripción | Ejemplo | Resultado esperado |
|---|---|---|---|---|---|---|
| **STRING** | `STRING <texto>` | 1.0 / 3.0 | ✅ Implementado | Escribe texto como pulsaciones de teclado (mayúsculas con SHIFT automáticamente). | `STRING Hola mundo` | El texto se escribe en la aplicación con foco. |
| **STRINGLN** | `STRINGLN <texto>` | 1.0 / 3.0 | ✅ Implementado | Como STRING pero finaliza pulsando ENTER. | `STRINGLN echo hola` | Escribe la línea y pulsa ENTER. |
| **STRING (bloque)** | `STRING … END_STRING` | 3.0 | ✅ Implementado | Colapsa varias líneas en una sola: elimina saltos y espacios iniciales (se unen con un espacio). | `STRING ·   línea1 ·   línea2 · END_STRING` | Escribe 'línea1 línea2' en una sola línea. |
| **STRINGLN (bloque)** | `STRINGLN … END_STRINGLN` | 3.0 | ✅ Implementado | Here-doc: conserva saltos de línea y elimina la primera tabulación de cada línea; cada línea acaba con ENTER. | `STRINGLN · 	echo a · 	echo b · END_STRINGLN` | Escribe dos líneas con ENTER al final de cada una. |
| **STRING_DELAY** | `STRING_DELAY n` | — | ⏳ Pendiente — NO implementado (no se inventa soporte) | No aparece en la referencia rápida oficial de DS3 consultada; NO implementado para no inventar sintaxis. | `—` | — |

## timing

| Comando | Sintaxis | Versión | Estado | Descripción | Ejemplo | Resultado esperado |
|---|---|---|---|---|---|---|
| **DELAY** | `DELAY <ms>` | 1.0 / 3.0 | ✅ Implementado | Pausa en milisegundos (mínimo oficial 20; admite variable). En el simulador se escala con el control de velocidad. | `DELAY 1000` | El payload espera 1 segundo. |
| **$_JITTER_ENABLED / $_JITTER_MAX** | `$_JITTER_ENABLED = TRUE · $_JITTER_MAX = 50` | 3.0 | ✅ Implementado | Aleatoriza el tiempo entre pulsaciones (0–JITTER_MAX ms por tecla). | `$_JITTER_ENABLED = TRUE` | Pulsaciones con retardo aleatorio. |

## teclas

| Comando | Sintaxis | Versión | Estado | Descripción | Ejemplo | Resultado esperado |
|---|---|---|---|---|---|---|
| **ENTER** | `ENTER` | 1.0 / 3.0 | ✅ Implementado | Pulsa Enter. | `ENTER` | Nueva línea / confirmación. |
| **SPACE** | `SPACE` | 1.0 / 3.0 | ✅ Implementado | Pulsa Espacio. | `SPACE` | Espacio. |
| **TAB** | `TAB` | 1.0 / 3.0 | ✅ Implementado | Pulsa Tabulador. | `TAB` | Tabulación. |
| **ESCAPE** | `ESC \| ESCAPE` | 1.0 / 3.0 | ✅ Implementado | Pulsa Escape. | `ESCAPE` | Cierra diálogos / menús. |
| **BACKSPACE** | `BACKSPACE` | 1.0 / 3.0 | ✅ Implementado | Pulsa Retroceso. | `BACKSPACE` | Borra el carácter anterior. |
| **DELETE** | `DELETE \| DEL` | 1.0 / 3.0 | ✅ Implementado | Pulsa Suprimir. | `DEL` | Borra el carácter siguiente. |
| **cursores** | `UP DOWN LEFT RIGHT (alias *ARROW)` | 1.0 / 3.0 | ✅ Implementado | Teclas de cursor (UPARROW, DOWNARROW, LEFTARROW, RIGHTARROW son alias oficiales). | `DOWN` | Mueve el cursor/selección. |
| **PAGEUP/PAGEDOWN** | `PAGEUP \| PAGEDOWN` | 1.0 / 3.0 | ✅ Implementado | Re Pág / Av Pág. | `PAGEUP` | Desplazamiento de página. |
| **HOME/END** | `HOME \| END` | 1.0 / 3.0 | ✅ Implementado | Inicio / Fin. | `HOME` | Mueve el cursor al inicio/fin. |
| **INSERT** | `INSERT` | 1.0 / 3.0 | ✅ Implementado | Tecla Insertar. | `INSERT` | Conmuta inserción. |
| **PRINTSCREEN** | `PRINTSCREEN` | 1.0 / 3.0 | ✅ Implementado | Captura de pantalla. | `PRINTSCREEN` | Captura al portapapeles del host. |
| **MENU/APP** | `MENU \| APP` | 1.0 / 3.0 | ✅ Implementado | Tecla de menú contextual. | `MENU` | Abre el menú contextual. |
| **PAUSE/BREAK** | `PAUSE \| BREAK` | 1.0 / 3.0 | ✅ Implementado | Teclas Pausa / Interrumpir. | `PAUSE` | Pausa del sistema. |
| **F1–F12** | `F1 … F12` | 1.0 / 3.0 | ✅ Implementado | Teclas de función. | `F5` | Acción de la tecla de función. |
| **F0** | `F0` | — | ⏳ Pendiente — NO implementado (no se inventa soporte) | Aparece en la referencia oficial pero no tiene scancode HID estándar; no implementado. | `—` | — |

## modificadores

| Comando | Sintaxis | Versión | Estado | Descripción | Ejemplo | Resultado esperado |
|---|---|---|---|---|---|---|
| **CTRL/CONTROL** | `CTRL <tecla>` | 1.0 / 3.0 | ✅ Implementado | Mantén Control y pulsa tecla. | `CTRL s` | Combo Ctrl+S. |
| **SHIFT** | `SHIFT <tecla>` | 1.0 / 3.0 | ✅ Implementado | Mantén Shift y pulsa tecla. | `SHIFT a` | Letra mayúscula. |
| **ALT** | `ALT <tecla>` | 1.0 / 3.0 | ✅ Implementado | Mantén Alt y pulsa tecla. | `ALT F4` | Combo Alt+F4. |
| **GUI/WINDOWS/COMMAND** | `GUI <tecla> (alias: WINDOWS, COMMAND en macOS)` | 1.0 / 3.0 | ✅ Implementado | Tecla de sistema (Win/⌘). | `GUI r` | Abre Ejecutar en Windows. |
| **OPTION** | `OPTION <tecla>` | 3.0 (mac) | ✅ Implementado | Alt en teclados macOS (alias de ALT). | `COMMAND OPTION d` | Combo ⌘+⌥+D. |
| **combos encadenados** | `MOD MOD … <tecla>` | 1.0 / 3.0 | ✅ Implementado | Los modificadores se encadenan de forma arbitraria. | `CTRL ALT DELETE` | Combo Ctrl+Alt+Supr. |
| **INJECT_MOD** | `INJECT_MOD <mod…>` | 3.0 | ✅ Implementado | Pulsa y suelta modificadores sin tecla adicional. | `INJECT_MOD GUI` | Pulsación del modificador solo. |
| **HOLD/RELEASE** | `HOLD <tecla> … RELEASE <tecla>` | 3.0 | ✅ Implementado | Mantiene y libera teclas (varias simultáneas). | `HOLD SHIFT · STRING abc · RELEASE SHIFT` | Escribe ABC con Shift mantenido. |
| **modificador suelto (legado)** | `CTRL  \|  SHIFT  (línea propia)` | 1.0 | ✅ Implementado | En DuckyScript 1.0 un modificador solo en su línea lo pulsaba; el motor lo acepta como pulsación de modificadores (semántica INJECT_MOD). | `SHIFT` | Pulsa y suelta Shift. |

## bloqueo

| Comando | Sintaxis | Versión | Estado | Descripción | Ejemplo | Resultado esperado |
|---|---|---|---|---|---|---|
| **CAPSLOCK/NUMLOCK/SCROLLOCK** | `CAPSLOCK \| NUMLOCK \| SCROLLOCK` | 1.0 / 3.0 | 🟡 Implementado (semántica de entorno virtual) | Conmutan el bloqueo. En entorno virtual actualizan el estado interno de bloqueo simulado. | `CAPSLOCK` | Alterna Bloq Mayús. |
| **WAIT_FOR_CAPS_ON/OFF/CHANGE** | `WAIT_FOR_CAPS_ON \| _OFF \| _CHANGE` | 3.0 | 🟡 Implementado (semántica de entorno virtual) | Esperan el LED del host. En entorno virtual: se comprueba el estado simulado; si no se cumple, continúa con advertencia (no hay LED real observable). | `CAPSLOCK · WAIT_FOR_CAPS_ON` | Resuelve inmediatamente (estado simulado activo). |
| **WAIT_FOR_NUM_* / WAIT_FOR_SCROLL_*** | `WAIT_FOR_NUM_ON … \| WAIT_FOR_SCROLL_ON …` | 3.0 | 🟡 Implementado (semántica de entorno virtual) | Análogo a WAIT_FOR_CAPS_*. | `WAIT_FOR_NUM_ON` | Continúa con advertencia. |
| **SAVE/RESTORE_HOST_KEYBOARD_LOCK_STATE** | `SAVE_HOST_KEYBOARD_LOCK_STATE / RESTORE_…` | 3.0 | 🟡 Implementado (semántica de entorno virtual) | Guarda/restaura el estado de bloqueo (interno en entorno virtual). | `SAVE_HOST_KEYBOARD_LOCK_STATE` | Estado guardado/restaurado. |

## aleatorio

| Comando | Sintaxis | Versión | Estado | Descripción | Ejemplo | Resultado esperado |
|---|---|---|---|---|---|---|
| **RANDOM_LOWERCASE_LETTER** | `RANDOM_LOWERCASE_LETTER` | 3.0 | ✅ Implementado | Inyecta una letra minúscula aleatoria. | `RANDOM_LOWERCASE_LETTER` | Letra a–z inyectada. |
| **RANDOM_UPPERCASE_LETTER** | `RANDOM_UPPERCASE_LETTER` | 3.0 | ✅ Implementado | Inyecta una letra mayúscula aleatoria. | `RANDOM_UPPERCASE_LETTER` | Letra A–Z inyectada. |
| **RANDOM_LETTER** | `RANDOM_LETTER` | 3.0 | ✅ Implementado | Inyecta una letra cualquiera. | `RANDOM_LETTER` | Letra inyectada. |
| **RANDOM_NUMBER** | `RANDOM_NUMBER` | 3.0 | ✅ Implementado | Inyecta un dígito aleatorio. | `RANDOM_NUMBER` | Dígito inyectado. |
| **RANDOM_SPECIAL** | `RANDOM_SPECIAL` | 3.0 | ✅ Implementado | Inyecta un carácter especial aleatorio (si existe en la distribución; si no, advertencia). | `RANDOM_SPECIAL` | Carácter especial inyectado. |
| **RANDOM_CHAR** | `RANDOM_CHAR` | 3.0 | ✅ Implementado | Inyecta letra o dígito aleatorio. | `RANDOM_CHAR` | Alfanumérico inyectado. |
| **$_RANDOM_INT** | `VAR $X = $_RANDOM_INT` | 3.0 | ✅ Implementado | Entero aleatorio entre $_RANDOM_MIN y $_RANDOM_MAX (settables 0–65535). | `VAR $X = $_RANDOM_INT` | $X recibe un valor aleatorio en el rango. |

## variables

| Comando | Sintaxis | Versión | Estado | Descripción | Ejemplo | Resultado esperado |
|---|---|---|---|---|---|---|
| **VAR** | `VAR $NOMBRE = <expr>` | 3.0 | ✅ Implementado | Declara e inicializa una variable (entero sin signo 0–65535 o booleano). | `VAR $CONTADOR = 0` | Variable inicializada. |
| **asignación** | `$NOMBRE = <expr>` | 3.0 | ✅ Implementado | Reasignación (el ejemplo oficial usa $FOO = ( $FOO + 1 )). | `$CONTADOR = ( $CONTADOR + 1 )` | Variable actualizada. |
| **DEFINE** | `DEFINE #NOMBRE <valor>` | 3.0 | ✅ Implementado | Constante de compilación: sustitución textual en el momento del parseo. | `DEFINE #MENSAJE Hola · STRING #MENSAJE` | Escribe 'Hola'. |
| **operadores** | `+ - * / % ^ · == != < > <= >= · && \|\| · & \| >> <<` | 3.0 | ✅ Implementado | Aritmética (con envolvimiento 16 bits), comparaciones, lógicos de cortocircuito y bit a bit. Paréntesis recomendados (oficialmente exigidos para precedencia). | `VAR $R = ( ( 2 ^ 10 ) % 1024 )` | $R = 0. |

## control

| Comando | Sintaxis | Versión | Estado | Descripción | Ejemplo | Resultado esperado |
|---|---|---|---|---|---|---|
| **IF/ELSE IF/ELSE/END_IF** | `IF ( c ) THEN … ELSE IF ( c ) THEN … ELSE … END_IF` | 3.0 | ✅ Implementado | Estructura condicional con elipsis ELSE IF y ELSE. | `IF ( $X > 5 ) THEN · STRING alto · ELSE IF ( $X > 2 ) THEN · STRING medio · ELSE · STRING bajo · END_IF` | Escribe alto/medio/bajo según $X. |
| **WHILE/END_WHILE** | `WHILE ( c ) … END_WHILE` | 3.0 | ✅ Implementado | Bucle mientras la condición sea verdadera. En laboratorio hay guardia contra bucles infinitos (max_loop_iterations). | `VAR $I = 0 · WHILE ( $I < 3 ) · STRINGLN paso · $I = ( $I + 1 ) · END_WHILE` | Escribe 'paso' tres veces. |
| **FUNCTION/END_FUNCTION** | `FUNCTION f() … END_FUNCTION` | 3.0 | ✅ Implementado | Define una función; llamada como f(). Variables globales. | `FUNCTION SALUDA() · STRINGLN hola · END_FUNCTION · SALUDA()` | Escribe 'hola'. |
| **RETURN** | `RETURN [<expr>]` | 3.0 | ✅ Implementado | Termina la función devolviendo entero o booleano. | `FUNCTION UNO() · RETURN 1 · END_FUNCTION` | La función devuelve 1. |
| **RESTART_PAYLOAD** | `RESTART_PAYLOAD` | 3.0 | ✅ Implementado | Reinicia el payload desde el principio (guardia: máx. 5 reinicios en laboratorio). | `RESTART_PAYLOAD` | El payload vuelve a empezar. |
| **STOP_PAYLOAD** | `STOP_PAYLOAD` | 3.0 | ✅ Implementado | Detiene la ejecución. | `STOP_PAYLOAD` | Payload detenido. |
| **RESET** | `RESET` | 3.0 | ✅ Implementado | Vacía el búfer de pulsaciones del dispositivo. | `RESET` | Búfer vaciado. |
| **REPEAT** | `REPEAT <n>` | 1.0 (legado) | ✅ Implementado | Legado DS 1.0: repite n veces la instrucción de inyección anterior. No aparece en la referencia rápida DS3; se conserva por compatibilidad con payloads 1.0. | `STRINGLN hola · REPEAT 3` | Escribe 'hola' cuatro veces (la original + 3). |

## dispositivo

| Comando | Sintaxis | Versión | Estado | Descripción | Ejemplo | Resultado esperado |
|---|---|---|---|---|---|---|
| **ATTACKMODE** | `ATTACKMODE HID [STORAGE] [VID_ PID_ MAN_ PROD_ SERIAL_]` | 3.0 | 🟠 Aceptado, no-op en entorno virtual (específico de dispositivo) | Configura el modo USB del dispositivo físico. En entorno virtual no hay bus USB: no-op con advertencia. | `ATTACKMODE HID` | Advertencia; no afecta a la VM. |
| **LED_OFF/LED_R/LED_G** | `LED_R` | 3.0 | 🟠 Aceptado, no-op en entorno virtual (específico de dispositivo) | LEDs del dispositivo físico. Sin efecto virtual. | `LED_G` | Advertencia; no-op. |
| **WAIT_FOR_BUTTON_PRESS / BUTTON_DEF / ENABLE/DISABLE_BUTTON** | `WAIT_FOR_BUTTON_PRESS · BUTTON_DEF … END_BUTTON` | 3.0 | 🟠 Aceptado, no-op en entorno virtual (específico de dispositivo) | Botón físico del Rubber Ducky. El cuerpo de BUTTON_DEF no se ejecuta en entorno virtual. | `BUTTON_DEF · STRINGLN botón · END_BUTTON` | Bloque registrado pero no ejecutado; advertencia. |
| **HIDE_PAYLOAD / RESTORE_PAYLOAD** | `HIDE_PAYLOAD` | 3.0 | 🟠 Aceptado, no-op en entorno virtual (específico de dispositivo) | Oculta inject.bin/seed.bin en la MicroSD. No aplicable. | `HIDE_PAYLOAD` | Advertencia; no-op. |
| **EXFIL / $_EXFIL_MODE_ENABLED** | `EXFIL $V` | 3.0 | 🟠 Aceptado, no-op en entorno virtual (específico de dispositivo) | Exfiltración por keystroke reflection a loot.bin. NO implementada en el motor por diseño (educativo, sin exfiltración). | `EXFIL $V` | Advertencia; no-op. |
| **SAVEKEYS / MATCH** | `SAVEKEYS` | 2.x | 🟠 Aceptado, no-op en entorno virtual (específico de dispositivo) | Solo Key Croc (keylogging/deferred). No implementado. | `—` | Advertencia; no-op. |
| **QUACK / storage** | `QUACK <archivo>` | 2.x | 🟠 Aceptado, no-op en entorno virtual (específico de dispositivo) | Ejecuta payload desde la MicroSD del dispositivo. No aplicable a entornos virtuales. | `—` | Advertencia; no-op. |
| **Keystroke Reflection** | `$_EXFIL_MODE_ENABLED = TRUE` | 3.0 | 🟠 Aceptado, no-op en entorno virtual (específico de dispositivo) | Exfiltración mediante LEDs de bloqueo. No implementada (no hay LED de host real ni exfiltración). | `—` | Advertencia; no-op. |
| **$_OS (extensión OS_DETECT)** | `IF ( $_OS == WINDOWS ) THEN` | 3.0 (extensión) | 🟡 Implementado (semántica de entorno virtual) | Parcial: $_OS está disponible en el motor con el SO objetivo del entorno seleccionado (WINDOWS/MACOS/LINUX); la detección real por LEDs del dispositivo no se simula. | `IF ( $_OS == LINUX ) THEN · STRINGLN linux · END_IF` | Funciona con el SO objetivo configurado. |

---

## Notas de implementación

- **Semántica DS3:** variables enteras sin signo de 16 bits (0–65535 con
  envolvimiento), booleans TRUE/FALSE, paréntesis recomendados (obligados
  por la guía oficial para precedencia; el parser admite precedencia estándar).
- **DELAY mínimo:** 20 ms según la referencia oficial; valores menores generan
  advertencia `DUCKY-W003` sin alterar el valor.
- **Teclas muertas:** los caracteres compuestos (á, é, ü…) se inyectan como la
  secuencia física real [tecla muerta, letra]; el huésped compone el glifo.
- **Distribuciones:** EN-US, ES-ES y ES-419 derivadas de xkeyboard-config
  (freedesktop.org). Los caracteres inexistentes en una distribución se
  reportan como `unmapped_char` y no se inyectan (p. ej. `ñ` o `á` en EN-US,
  apóstrofo ASCII en ES-ES).
- **Guardias de laboratorio:** WHILE limitado (`max_loop_iterations`, 100000
  por defecto), recursión limitada (100), RESTART_PAYLOAD limitado (5). Son
  límites del laboratorio, no reglas del lenguaje.
- **Comandos de dispositivo** (ATTACKMODE, LED_*, botón, exfil, SAVEKEYS/MATCH,
  QUACK): el parser los acepta para no romper payloads reales, pero el
  intérprete los marca explícitamente como sin efecto y no simula su resultado.
- **STRING_DELAY y F0:** no aparecen implementables en la referencia oficial
  consultada; quedan en «pendiente» para no inventar sintaxis.
- **REPEAT:** comando legado de DuckyScript 1.0 (repite la instrucción de
  inyección anterior); se conserva por compatibilidad aunque no figure en la
  referencia rápida DS3 consultada.
