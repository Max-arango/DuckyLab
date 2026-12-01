"""Matriz de comandos DuckyScript — única fuente de verdad.

Cada instrucción: nombre, sintaxis, versión compatible, descripción,
ejemplo, resultado esperado y estado de implementación. De aquí se
generan: validación (comandos de dispositivo), autocompletado del IDE,
documentación integrada y docs/04-duckyscript-soporte.md.

Estados:
  implemented     — implementado y probado en este motor
  simulated       — implementado con semántica de entorno virtual
                    (lock-keys internas; sin LED de host real)
  device_only     — sintaxis aceptada; no-op en entorno virtual con
                    advertencia (comportamiento del dispositivo Hak5)
  pending         — NO implementado; se documenta para no inventar soporte

Fuente de la especificación: documentación oficial de Hak5
(documentation.hak5.org, DuckyScript Quick Reference, consultada
2026-12-01). Nada de esta matriz se ha inventado: lo no confirmado en la
documentación oficial queda en estado "pending".
"""
from __future__ import annotations

IMPLEMENTED = "implemented"
SIMULATED = "simulated"
DEVICE_ONLY = "device_only"
PENDING = "pending"

COMMANDS: list[dict] = [
    # -------------------------------------------------------- inyección de texto
    {"name": "STRING", "syntax": "STRING <texto>", "version": "1.0 / 3.0",
     "category": "texto",
     "description": "Escribe texto como pulsaciones de teclado (mayúsculas "
                    "con SHIFT automáticamente).",
     "example": "STRING Hola mundo",
     "expected": "El texto se escribe en la aplicación con foco.",
     "status": IMPLEMENTED},
    {"name": "STRINGLN", "syntax": "STRINGLN <texto>", "version": "1.0 / 3.0",
     "category": "texto",
     "description": "Como STRING pero finaliza pulsando ENTER.",
     "example": "STRINGLN echo hola",
     "expected": "Escribe la línea y pulsa ENTER.",
     "status": IMPLEMENTED},
    {"name": "STRING (bloque)", "syntax": "STRING … END_STRING",
     "version": "3.0", "category": "texto",
     "description": "Colapsa varias líneas en una sola: elimina saltos y "
                    "espacios iniciales (se unen con un espacio).",
     "example": "STRING\n  línea1\n  línea2\nEND_STRING",
     "expected": "Escribe 'línea1 línea2' en una sola línea.",
     "status": IMPLEMENTED},
    {"name": "STRINGLN (bloque)", "syntax": "STRINGLN … END_STRINGLN",
     "version": "3.0", "category": "texto",
     "description": "Here-doc: conserva saltos de línea y elimina la primera "
                    "tabulación de cada línea; cada línea acaba con ENTER.",
     "example": "STRINGLN\n\techo a\n\techo b\nEND_STRINGLN",
     "expected": "Escribe dos líneas con ENTER al final de cada una.",
     "status": IMPLEMENTED},
    {"name": "STRING_DELAY", "syntax": "STRING_DELAY n", "version": "—",
     "category": "texto",
     "description": "No aparece en la referencia rápida oficial de DS3 "
                    "consultada; NO implementado para no inventar sintaxis.",
     "example": "—", "expected": "—", "status": PENDING},

    # ---------------------------------------------------------------- delays
    {"name": "DELAY", "syntax": "DELAY <ms>", "version": "1.0 / 3.0",
     "category": "timing",
     "description": "Pausa en milisegundos (mínimo oficial 20; admite "
                    "variable). En el simulador se escala con el control de "
                    "velocidad.",
     "example": "DELAY 1000",
     "expected": "El payload espera 1 segundo.",
     "status": IMPLEMENTED},

    # ------------------------------------------------------------- teclas
    {"name": "ENTER", "syntax": "ENTER", "version": "1.0 / 3.0",
     "category": "teclas", "description": "Pulsa Enter.",
     "example": "ENTER", "expected": "Nueva línea / confirmación.",
     "status": IMPLEMENTED},
    {"name": "SPACE", "syntax": "SPACE", "version": "1.0 / 3.0",
     "category": "teclas", "description": "Pulsa Espacio.",
     "example": "SPACE", "expected": "Espacio.", "status": IMPLEMENTED},
    {"name": "TAB", "syntax": "TAB", "version": "1.0 / 3.0",
     "category": "teclas", "description": "Pulsa Tabulador.",
     "example": "TAB", "expected": "Tabulación.", "status": IMPLEMENTED},
    {"name": "ESCAPE", "syntax": "ESC | ESCAPE", "version": "1.0 / 3.0",
     "category": "teclas", "description": "Pulsa Escape.",
     "example": "ESCAPE", "expected": "Cierra diálogos / menús.",
     "status": IMPLEMENTED},
    {"name": "BACKSPACE", "syntax": "BACKSPACE", "version": "1.0 / 3.0",
     "category": "teclas", "description": "Pulsa Retroceso.",
     "example": "BACKSPACE", "expected": "Borra el carácter anterior.",
     "status": IMPLEMENTED},
    {"name": "DELETE", "syntax": "DELETE | DEL", "version": "1.0 / 3.0",
     "category": "teclas", "description": "Pulsa Suprimir.",
     "example": "DEL", "expected": "Borra el carácter siguiente.",
     "status": IMPLEMENTED},
    {"name": "cursores", "syntax": "UP DOWN LEFT RIGHT (alias *ARROW)",
     "version": "1.0 / 3.0", "category": "teclas",
     "description": "Teclas de cursor (UPARROW, DOWNARROW, LEFTARROW, "
                    "RIGHTARROW son alias oficiales).",
     "example": "DOWN", "expected": "Mueve el cursor/selección.",
     "status": IMPLEMENTED},
    {"name": "PAGEUP/PAGEDOWN", "syntax": "PAGEUP | PAGEDOWN",
     "version": "1.0 / 3.0", "category": "teclas",
     "description": "Re Pág / Av Pág.", "example": "PAGEUP",
     "expected": "Desplazamiento de página.", "status": IMPLEMENTED},
    {"name": "HOME/END", "syntax": "HOME | END", "version": "1.0 / 3.0",
     "category": "teclas", "description": "Inicio / Fin.",
     "example": "HOME", "expected": "Mueve el cursor al inicio/fin.",
     "status": IMPLEMENTED},
    {"name": "INSERT", "syntax": "INSERT", "version": "1.0 / 3.0",
     "category": "teclas", "description": "Tecla Insertar.",
     "example": "INSERT", "expected": "Conmuta inserción.",
     "status": IMPLEMENTED},
    {"name": "PRINTSCREEN", "syntax": "PRINTSCREEN", "version": "1.0 / 3.0",
     "category": "teclas", "description": "Captura de pantalla.",
     "example": "PRINTSCREEN", "expected": "Captura al portapapeles del host.",
     "status": IMPLEMENTED},
    {"name": "MENU/APP", "syntax": "MENU | APP", "version": "1.0 / 3.0",
     "category": "teclas", "description": "Tecla de menú contextual.",
     "example": "MENU", "expected": "Abre el menú contextual.",
     "status": IMPLEMENTED},
    {"name": "PAUSE/BREAK", "syntax": "PAUSE | BREAK", "version": "1.0 / 3.0",
     "category": "teclas", "description": "Teclas Pausa / Interrumpir.",
     "example": "PAUSE", "expected": "Pausa del sistema.", "status": IMPLEMENTED},
    {"name": "F1–F12", "syntax": "F1 … F12", "version": "1.0 / 3.0",
     "category": "teclas", "description": "Teclas de función.",
     "example": "F5", "expected": "Acción de la tecla de función.",
     "status": IMPLEMENTED},
    {"name": "F0", "syntax": "F0", "version": "—", "category": "teclas",
     "description": "Aparece en la referencia oficial pero no tiene scancode "
                    "HID estándar; no implementado.",
     "example": "—", "expected": "—", "status": PENDING},

    # -------------------------------------------------------- modificadores
    {"name": "CTRL/CONTROL", "syntax": "CTRL <tecla>", "version": "1.0 / 3.0",
     "category": "modificadores", "description": "Mantén Control y pulsa tecla.",
     "example": "CTRL s", "expected": "Combo Ctrl+S.", "status": IMPLEMENTED},
    {"name": "SHIFT", "syntax": "SHIFT <tecla>", "version": "1.0 / 3.0",
     "category": "modificadores", "description": "Mantén Shift y pulsa tecla.",
     "example": "SHIFT a", "expected": "Letra mayúscula.", "status": IMPLEMENTED},
    {"name": "ALT", "syntax": "ALT <tecla>", "version": "1.0 / 3.0",
     "category": "modificadores", "description": "Mantén Alt y pulsa tecla.",
     "example": "ALT F4", "expected": "Combo Alt+F4.", "status": IMPLEMENTED},
    {"name": "GUI/WINDOWS/COMMAND",
     "syntax": "GUI <tecla> (alias: WINDOWS, COMMAND en macOS)",
     "version": "1.0 / 3.0", "category": "modificadores",
     "description": "Tecla de sistema (Win/⌘).",
     "example": "GUI r", "expected": "Abre Ejecutar en Windows.",
     "status": IMPLEMENTED},
    {"name": "OPTION", "syntax": "OPTION <tecla>", "version": "3.0 (mac)",
     "category": "modificadores",
     "description": "Alt en teclados macOS (alias de ALT).",
     "example": "COMMAND OPTION d", "expected": "Combo ⌘+⌥+D.",
     "status": IMPLEMENTED},
    {"name": "combos encadenados", "syntax": "MOD MOD … <tecla>",
     "version": "1.0 / 3.0", "category": "modificadores",
     "description": "Los modificadores se encadenan de forma arbitraria.",
     "example": "CTRL ALT DELETE", "expected": "Combo Ctrl+Alt+Supr.",
     "status": IMPLEMENTED},
    {"name": "INJECT_MOD", "syntax": "INJECT_MOD <mod…>", "version": "3.0",
     "category": "modificadores",
     "description": "Pulsa y suelta modificadores sin tecla adicional.",
     "example": "INJECT_MOD GUI", "expected": "Pulsación del modificador solo.",
     "status": IMPLEMENTED},
    {"name": "HOLD/RELEASE", "syntax": "HOLD <tecla> … RELEASE <tecla>",
     "version": "3.0", "category": "modificadores",
     "description": "Mantiene y libera teclas (varias simultáneas).",
     "example": "HOLD SHIFT\nSTRING abc\nRELEASE SHIFT",
     "expected": "Escribe ABC con Shift mantenido.",
     "status": IMPLEMENTED},
    {"name": "modificador suelto (legado)",
     "syntax": "CTRL  |  SHIFT  (línea propia)", "version": "1.0",
     "category": "modificadores",
     "description": "En DuckyScript 1.0 un modificador solo en su línea lo "
                    "pulsaba; el motor lo acepta como pulsación de "
                    "modificadores (semántica INJECT_MOD).",
     "example": "SHIFT", "expected": "Pulsa y suelta Shift.",
     "status": IMPLEMENTED},

    # ------------------------------------------------------------- lock keys
    {"name": "CAPSLOCK/NUMLOCK/SCROLLOCK",
     "syntax": "CAPSLOCK | NUMLOCK | SCROLLOCK", "version": "1.0 / 3.0",
     "category": "bloqueo",
     "description": "Conmutan el bloqueo. En entorno virtual actualizan el "
                    "estado interno de bloqueo simulado.",
     "example": "CAPSLOCK", "expected": "Alterna Bloq Mayús.",
     "status": SIMULATED},
    {"name": "WAIT_FOR_CAPS_ON/OFF/CHANGE",
     "syntax": "WAIT_FOR_CAPS_ON | _OFF | _CHANGE", "version": "3.0",
     "category": "bloqueo",
     "description": "Esperan el LED del host. En entorno virtual: se "
                    "comprueba el estado simulado; si no se cumple, continúa "
                    "con advertencia (no hay LED real observable).",
     "example": "CAPSLOCK\nWAIT_FOR_CAPS_ON",
     "expected": "Resuelve inmediatamente (estado simulado activo).",
     "status": SIMULATED},
    {"name": "WAIT_FOR_NUM_* / WAIT_FOR_SCROLL_*",
     "syntax": "WAIT_FOR_NUM_ON … | WAIT_FOR_SCROLL_ON …", "version": "3.0",
     "category": "bloqueo", "description": "Análogo a WAIT_FOR_CAPS_*.",
     "example": "WAIT_FOR_NUM_ON", "expected": "Continúa con advertencia.",
     "status": SIMULATED},
    {"name": "SAVE/RESTORE_HOST_KEYBOARD_LOCK_STATE",
     "syntax": "SAVE_HOST_KEYBOARD_LOCK_STATE / RESTORE_…", "version": "3.0",
     "category": "bloqueo",
     "description": "Guarda/restaura el estado de bloqueo (interno en "
                    "entorno virtual).",
     "example": "SAVE_HOST_KEYBOARD_LOCK_STATE",
     "expected": "Estado guardado/restaurado.", "status": SIMULATED},

    # ------------------------------------------------------------- aleatorio
    {"name": "RANDOM_LOWERCASE_LETTER", "syntax": "RANDOM_LOWERCASE_LETTER",
     "version": "3.0", "category": "aleatorio",
     "description": "Inyecta una letra minúscula aleatoria.",
     "example": "RANDOM_LOWERCASE_LETTER", "expected": "Letra a–z inyectada.",
     "status": IMPLEMENTED},
    {"name": "RANDOM_UPPERCASE_LETTER", "syntax": "RANDOM_UPPERCASE_LETTER",
     "version": "3.0", "category": "aleatorio",
     "description": "Inyecta una letra mayúscula aleatoria.",
     "example": "RANDOM_UPPERCASE_LETTER", "expected": "Letra A–Z inyectada.",
     "status": IMPLEMENTED},
    {"name": "RANDOM_LETTER", "syntax": "RANDOM_LETTER", "version": "3.0",
     "category": "aleatorio", "description": "Inyecta una letra cualquiera.",
     "example": "RANDOM_LETTER", "expected": "Letra inyectada.",
     "status": IMPLEMENTED},
    {"name": "RANDOM_NUMBER", "syntax": "RANDOM_NUMBER", "version": "3.0",
     "category": "aleatorio", "description": "Inyecta un dígito aleatorio.",
     "example": "RANDOM_NUMBER", "expected": "Dígito inyectado.",
     "status": IMPLEMENTED},
    {"name": "RANDOM_SPECIAL", "syntax": "RANDOM_SPECIAL", "version": "3.0",
     "category": "aleatorio",
     "description": "Inyecta un carácter especial aleatorio (si existe en la "
                    "distribución; si no, advertencia).",
     "example": "RANDOM_SPECIAL", "expected": "Carácter especial inyectado.",
     "status": IMPLEMENTED},
    {"name": "RANDOM_CHAR", "syntax": "RANDOM_CHAR", "version": "3.0",
     "category": "aleatorio",
     "description": "Inyecta letra o dígito aleatorio.",
     "example": "RANDOM_CHAR", "expected": "Alfanumérico inyectado.",
     "status": IMPLEMENTED},
    {"name": "$_RANDOM_INT", "syntax": "VAR $X = $_RANDOM_INT",
     "version": "3.0", "category": "aleatorio",
     "description": "Entero aleatorio entre $_RANDOM_MIN y $_RANDOM_MAX "
                    "(settables 0–65535).",
     "example": "VAR $X = $_RANDOM_INT",
     "expected": "$X recibe un valor aleatorio en el rango.",
     "status": IMPLEMENTED},

    # ------------------------------------------------------------ variables
    {"name": "VAR", "syntax": "VAR $NOMBRE = <expr>", "version": "3.0",
     "category": "variables",
     "description": "Declara e inicializa una variable (entero sin signo "
                    "0–65535 o booleano).",
     "example": "VAR $CONTADOR = 0",
     "expected": "Variable inicializada.", "status": IMPLEMENTED},
    {"name": "asignación", "syntax": "$NOMBRE = <expr>", "version": "3.0",
     "category": "variables",
     "description": "Reasignación (el ejemplo oficial usa "
                    "$FOO = ( $FOO + 1 )).",
     "example": "$CONTADOR = ( $CONTADOR + 1 )",
     "expected": "Variable actualizada.", "status": IMPLEMENTED},
    {"name": "DEFINE", "syntax": "DEFINE #NOMBRE <valor>", "version": "3.0",
     "category": "variables",
     "description": "Constante de compilación: sustitución textual en el "
                    "momento del parseo.",
     "example": "DEFINE #MENSAJE Hola\nSTRING #MENSAJE",
     "expected": "Escribe 'Hola'.", "status": IMPLEMENTED},
    {"name": "operadores", "syntax": "+ - * / % ^ · == != < > <= >= · && || "
            "· & | >> <<", "version": "3.0", "category": "variables",
     "description": "Aritmética (con envolvimiento 16 bits), comparaciones, "
                    "lógicos de cortocircuito y bit a bit. Paréntesis "
                    "recomendados (oficialmente exigidos para precedencia).",
     "example": "VAR $R = ( ( 2 ^ 10 ) % 1024 )",
     "expected": "$R = 0.", "status": IMPLEMENTED},

    # ---------------------------------------------------------- control flujo
    {"name": "IF/ELSE IF/ELSE/END_IF",
     "syntax": "IF ( c ) THEN … ELSE IF ( c ) THEN … ELSE … END_IF",
     "version": "3.0", "category": "control",
     "description": "Estructura condicional con elipsis ELSE IF y ELSE.",
     "example": "IF ( $X > 5 ) THEN\nSTRING alto\nELSE IF ( $X > 2 ) THEN\nSTRING medio\nELSE\nSTRING bajo\nEND_IF",
     "expected": "Escribe alto/medio/bajo según $X.", "status": IMPLEMENTED},
    {"name": "WHILE/END_WHILE", "syntax": "WHILE ( c ) … END_WHILE",
     "version": "3.0", "category": "control",
     "description": "Bucle mientras la condición sea verdadera. En laboratorio "
                    "hay guardia contra bucles infinitos "
                    "(max_loop_iterations).",
     "example": "VAR $I = 0\nWHILE ( $I < 3 )\nSTRINGLN paso\n$I = ( $I + 1 )\nEND_WHILE",
     "expected": "Escribe 'paso' tres veces.", "status": IMPLEMENTED},
    {"name": "FUNCTION/END_FUNCTION", "syntax": "FUNCTION f() … END_FUNCTION",
     "version": "3.0", "category": "control",
     "description": "Define una función; llamada como f(). Variables globales.",
     "example": "FUNCTION SALUDA()\nSTRINGLN hola\nEND_FUNCTION\nSALUDA()",
     "expected": "Escribe 'hola'.", "status": IMPLEMENTED},
    {"name": "RETURN", "syntax": "RETURN [<expr>]", "version": "3.0",
     "category": "control",
     "description": "Termina la función devolviendo entero o booleano.",
     "example": "FUNCTION UNO()\nRETURN 1\nEND_FUNCTION",
     "expected": "La función devuelve 1.", "status": IMPLEMENTED},
    {"name": "RESTART_PAYLOAD", "syntax": "RESTART_PAYLOAD", "version": "3.0",
     "category": "control", "description": "Reinicia el payload desde el "
                    "principio (guardia: máx. 5 reinicios en laboratorio).",
     "example": "RESTART_PAYLOAD", "expected": "El payload vuelve a empezar.",
     "status": IMPLEMENTED},
    {"name": "STOP_PAYLOAD", "syntax": "STOP_PAYLOAD", "version": "3.0",
     "category": "control", "description": "Detiene la ejecución.",
     "example": "STOP_PAYLOAD", "expected": "Payload detenido.",
     "status": IMPLEMENTED},
    {"name": "RESET", "syntax": "RESET", "version": "3.0", "category": "control",
     "description": "Vacía el búfer de pulsaciones del dispositivo.",
     "example": "RESET", "expected": "Búfer vaciado.", "status": IMPLEMENTED},
    {"name": "REPEAT", "syntax": "REPEAT <n>", "version": "1.0 (legado)",
     "category": "control",
     "description": "Legado DS 1.0: repite n veces la instrucción de "
                    "inyección anterior. No aparece en la referencia rápida "
                    "DS3; se conserva por compatibilidad con payloads 1.0.",
     "example": "STRINGLN hola\nREPEAT 3",
     "expected": "Escribe 'hola' cuatro veces (la original + 3).",
     "status": IMPLEMENTED},

    # --------------------------------------------------------------- jitter
    {"name": "$_JITTER_ENABLED / $_JITTER_MAX",
     "syntax": "$_JITTER_ENABLED = TRUE · $_JITTER_MAX = 50",
     "version": "3.0", "category": "timing",
     "description": "Aleatoriza el tiempo entre pulsaciones (0–JITTER_MAX ms "
                    "por tecla).",
     "example": "$_JITTER_ENABLED = TRUE",
     "expected": "Pulsaciones con retardo aleatorio.",
     "status": IMPLEMENTED},

    # ------------------------------------------- específicos de dispositivo
    {"name": "ATTACKMODE", "syntax": "ATTACKMODE HID [STORAGE] [VID_ PID_ MAN_ PROD_ SERIAL_]",
     "version": "3.0", "category": "dispositivo",
     "description": "Configura el modo USB del dispositivo físico. En "
                    "entorno virtual no hay bus USB: no-op con advertencia.",
     "example": "ATTACKMODE HID", "expected": "Advertencia; no afecta a la VM.",
     "status": DEVICE_ONLY},
    {"name": "LED_OFF/LED_R/LED_G", "syntax": "LED_R", "version": "3.0",
     "category": "dispositivo",
     "description": "LEDs del dispositivo físico. Sin efecto virtual.",
     "example": "LED_G", "expected": "Advertencia; no-op.",
     "status": DEVICE_ONLY},
    {"name": "WAIT_FOR_BUTTON_PRESS / BUTTON_DEF / ENABLE/DISABLE_BUTTON",
     "syntax": "WAIT_FOR_BUTTON_PRESS · BUTTON_DEF … END_BUTTON",
     "version": "3.0", "category": "dispositivo",
     "description": "Botón físico del Rubber Ducky. El cuerpo de BUTTON_DEF "
                    "no se ejecuta en entorno virtual.",
     "example": "BUTTON_DEF\nSTRINGLN botón\nEND_BUTTON",
     "expected": "Bloque registrado pero no ejecutado; advertencia.",
     "status": DEVICE_ONLY},
    {"name": "HIDE_PAYLOAD / RESTORE_PAYLOAD",
     "syntax": "HIDE_PAYLOAD", "version": "3.0", "category": "dispositivo",
     "description": "Oculta inject.bin/seed.bin en la MicroSD. No aplicable.",
     "example": "HIDE_PAYLOAD", "expected": "Advertencia; no-op.",
     "status": DEVICE_ONLY},
    {"name": "EXFIL / $_EXFIL_MODE_ENABLED", "syntax": "EXFIL $V",
     "version": "3.0", "category": "dispositivo",
     "description": "Exfiltración por keystroke reflection a loot.bin. NO "
                    "implementada en el motor por diseño (educativo, sin "
                    "exfiltración).",
     "example": "EXFIL $V", "expected": "Advertencia; no-op.",
     "status": DEVICE_ONLY},
    {"name": "SAVEKEYS / MATCH", "syntax": "SAVEKEYS", "version": "2.x",
     "category": "dispositivo",
     "description": "Solo Key Croc (keylogging/deferred). No implementado.",
     "example": "—", "expected": "Advertencia; no-op.", "status": DEVICE_ONLY},
    {"name": "QUACK / storage", "syntax": "QUACK <archivo>", "version": "2.x",
     "category": "dispositivo",
     "description": "Ejecuta payload desde la MicroSD del dispositivo. No "
                    "aplicable a entornos virtuales.",
     "example": "—", "expected": "Advertencia; no-op.", "status": DEVICE_ONLY},
    {"name": "Keystroke Reflection", "syntax": "$_EXFIL_MODE_ENABLED = TRUE",
     "version": "3.0", "category": "dispositivo",
     "description": "Exfiltración mediante LEDs de bloqueo. No implementada "
                    "(no hay LED de host real ni exfiltración).",
     "example": "—", "expected": "Advertencia; no-op.", "status": DEVICE_ONLY},
    {"name": "$_OS (extensión OS_DETECT)", "syntax": "IF ( $_OS == WINDOWS ) THEN",
     "version": "3.0 (extensión)", "category": "dispositivo",
     "description": "Parcial: $_OS está disponible en el motor con el SO "
                    "objetivo del entorno seleccionado (WINDOWS/MACOS/LINUX); "
                    "la detección real por LEDs del dispositivo no se simula.",
     "example": "IF ( $_OS == LINUX ) THEN\nSTRINGLN linux\nEND_IF",
     "expected": "Funciona con el SO objetivo configurado.",
     "status": SIMULATED},
]


def command_index() -> dict[str, dict]:
    """Índice por nombre (sin paréntesis/alias) para autocompletado."""
    out = {}
    for c in COMMANDS:
        base = c["name"].split(" ")[0].split("/")[0]
        out[base] = c
    return out


def is_device_command(word: str) -> bool:
    from .parser import DEVICE_COMMANDS
    return word.upper() in DEVICE_COMMANDS
