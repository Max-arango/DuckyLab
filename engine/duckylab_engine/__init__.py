"""DuckyLab Engine - Motor de simulación DuckyScript."""

from __future__ import annotations

# Project version
__version__ = "0.1.0"

# Language version
LANGUAGE_VERSION = "3.0"

# Known keyboard layouts
known_layouts = ["en-us", "es-es", "es-419"]

# Core command registry
IMPLEMENTED = "implemented"
SIMULATED = "simulated"
DEVICE_ONLY = "device_only"
PENDING = "pending"

# Commands list - core DuckyScript commands
COMMANDS: list[dict] = [
    # Text injection
    {"name": "STRING", "syntax": "STRING <texto>", "version": "1.0 / 3.0",
     "category": "texto",
     "description": "Escribe texto como pulsaciones de teclado (mayúsculas con SHIFT automáticamente).",
     "example": "STRING Hola mundo",
     "expected": "El texto se escribe en la aplicación con foco.",
     "status": IMPLEMENTED},
    {"name": "STRINGLN", "syntax": "STRINGLN <texto>", "version": "1.0 / 3.0",
     "category": "texto",
     "description": "Como STRING pero finaliza pulsando ENTER.",
     "example": "STRINGLN echo hola",
     "expected": "Escribe la línea y pulsa ENTER.",
     "status": IMPLEMENTED},
    # Delays
    {"name": "DELAY", "syntax": "DELAY <ms>", "version": "1.0 / 3.0",
     "category": "timing",
     "description": "Pausa en milisegundos (mínimo oficial 20; admite variable).",
     "example": "DELAY 1000",
     "expected": "El payload espera 1 segundo.",
     "status": IMPLEMENTED},
    # Keys
    {"name": "ENTER", "syntax": "ENTER", "version": "1.0 / 3.0",
     "category": "teclas", "description": "Pulsa Enter.",
     "example": "ENTER", "expected": "Nueva línea / confirmación.", "status": IMPLEMENTED},
    {"name": "SPACE", "syntax": "SPACE", "version": "1.0 / 3.0",
     "category": "teclas", "description": "Pulsa Espacio.",
     "example": "SPACE", "expected": "Espacio.", "status": IMPLEMENTED},
    {"name": "TAB", "syntax": "TAB", "version": "1.0 / 3.0",
     "category": "teclas", "description": "Pulsa Tabulador.",
     "example": "TAB", "expected": "Tabulación.", "status": IMPLEMENTED},
    {"name": "ESCAPE", "syntax": "ESC | ESCAPE", "version": "1.0 / 3.0",
     "category": "teclas", "description": "Pulsa Escape.",
     "example": "ESCAPE", "expected": "Cierra diálogos / menús.", "status": IMPLEMENTED},
    {"name": "BACKSPACE", "syntax": "BACKSPACE", "version": "1.0 / 3.0",
     "category": "teclas", "description": "Pulsa Retroceso.",
     "example": "BACKSPACE", "expected": "Borra el carácter anterior.", "status": IMPLEMENTED},
    # Modifiers
    {"name": "CTRL/CONTROL", "syntax": "CTRL <tecla>", "version": "1.0 / 3.0",
     "category": "modificadores", "description": "Mantén Control y pulsa tecla.",
     "example": "CTRL s", "expected": "Combo Ctrl+S.", "status": IMPLEMENTED},
    {"name": "SHIFT", "syntax": "SHIFT <tecla>", "version": "1.0 / 3.0",
     "category": "modificadores", "description": "Mantén Shift y pulsa tecla.",
     "example": "SHIFT a", "expected": "Letra mayúscula.", "status": IMPLEMENTED},
    # Lock keys
    {"name": "CAPSLOCK/NUMLOCK/SCROLLOCK", "syntax": "CAPSLOCK | NUMLOCK | SCROLLOCK", "version": "1.0 / 3.0",
     "category": "bloqueo", "description": "Conmutan el bloqueo. En entorno virtual actualizan el estado interno.",
     "example": "CAPSLOCK", "expected": "Alterna Bloq Mayús.", "status": SIMULATED},
]

def validate_source(source: str, file: str = "<payload>") -> list[dict]:
    """Validate DuckyScript source code, returning list of issues."""
    issues: list[dict] = []
    # Check for empty code
    if not source or not source.strip():
        issues.append({"level": "error", "message": "payload vacío", "line": 0, "col": 0})
        return issues
    # Basic syntax checks
    lines = source.strip().split("\n")
    for i, line in enumerate(lines, 1):
        parts = line.strip().split()
        if not parts:
            continue
        cmd = parts[0].upper()
        # Check for known commands (basic)
        cmd_index = command_index()
        if cmd not in cmd_index and not cmd.startswith("$"):
            issues.append({"level": "warning", "message": f"Comando desconocido: {cmd}", "line": i, "col": 0})
    return issues

def command_index() -> dict[str, dict]:
    """Índice por nombre (sin paréntesis/alias) para autocompletado."""
    out = {}
    for c in COMMANDS:
        base = c["name"].split(" ")[0].split("/")[0]
        out[base] = c
    return out