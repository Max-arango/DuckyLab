"""Errores del motor DuckyLab DuckyScript.

Todos los errores llevan archivo, línea, columna y código, como exige el encargo.
Códigos: DUCKY-Lxxx (léxico), DUCKY-Sxxx (sintaxis), DUCKY-Rxxx (ejecución).
"""
from __future__ import annotations


class DuckyError(Exception):
    """Base de todos los errores del motor."""

    def __init__(self, message: str, line: int | None = None, col: int | None = None,
                 file: str = "<payload>", code: str = "DUCKY-0000"):
        self.message = message
        self.line = line
        self.col = col
        self.file = file
        self.code = code
        loc = ""
        if line is not None:
            loc = f"{file}:{line}"
            if col is not None:
                loc += f":{col}"
        super().__init__(f"{loc} [{code}] {message}" if loc else f"[{code}] {message}")

    def to_dict(self) -> dict:
        return {"code": self.code, "file": self.file, "line": self.line,
                "col": self.col, "message": self.message}


class DuckyLexerError(DuckyError):
    pass


class DuckySyntaxError(DuckyError):
    """Error de validación sintáctica / parseo."""
    pass


class DuckyRuntimeError(DuckyError):
    pass


class DuckyValidationError(DuckyError):
    pass


class StopPayload(Exception):
    """STOP_PAYLOAD o detención: terminación ordenada del payload (no es un error)."""

    def __init__(self, message: str = "", line: int | None = None,
                 code: str = "DUCKY-R011"):
        super().__init__(message)
        self.message = message
        self.line = line
        self.code = code


class RestartPayload(Exception):
    """RESTART_PAYLOAD: reinicio del payload desde la primera instrucción."""


class LoopGuardExceeded(DuckyRuntimeError):
    """Guardia de laboratorio: evita bucles infinitos en entornos virtuales."""
