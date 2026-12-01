"""Nodos del AST de DuckyScript y expresiones.

Cada nodo conserva línea y columna para depuración y errores exactos.
"""
from __future__ import annotations

from dataclasses import dataclass, field


# ---------------------------------------------------------------- expresiones
@dataclass(frozen=True)
class Expr:
    line: int
    col: int = 0


@dataclass(frozen=True)
class NumExpr(Expr):
    value: int = 0


@dataclass(frozen=True)
class BoolExpr(Expr):
    value: bool = False


@dataclass(frozen=True)
class VarExpr(Expr):
    name: str = ""          # incluye el $ inicial, p. ej. "$COUNT" o "$_RANDOM_INT"

# Nombres reservados de SO para comparar con $_OS (extensión OS_DETECT)
OS_RESERVED = ("WINDOWS", "MACOS", "LINUX", "CHROMEOS", "ANDROID", "IOS")


@dataclass(frozen=True)
class OSNameExpr(Expr):
    value: str = ""         # WINDOWS / MACOS / LINUX / …


@dataclass(frozen=True)
class BinOpExpr(Expr):
    op: str = ""
    left: Expr = None
    right: Expr = None


@dataclass(frozen=True)
class UnOpExpr(Expr):
    op: str = ""            # "-" (único unario soportado)
    operand: Expr = None


# ------------------------------------------------------------------- sentencias
@dataclass
class Stmt:
    line: int
    col: int = 0

    @property
    def kind(self) -> str:
        return type(self).__name__


@dataclass
class DelayStmt(Stmt):
    ms: Expr = None


@dataclass
class TextStmt(Stmt):
    """STRING / STRINGLN (inline o bloque)."""
    mode: str = "STRING"        # STRING | STRINGLN
    text: str = ""


@dataclass
class ComboStmt(Stmt):
    """Combos de modificadores + tecla final. key=None → pulsar solo modificadores."""
    modifiers: tuple = ()
    key: str = ""               # "" si solo modificadores (INJECT_MOD / modificador suelto)


@dataclass
class HoldStmt(Stmt):
    key: str = ""


@dataclass
class ReleaseStmt(Stmt):
    key: str = ""


@dataclass
class LockKeyStmt(Stmt):
    """CAPSLOCK / NUMLOCK / SCROLLOCK (conmutan el estado simulado del host)."""
    key: str = ""


@dataclass
class VarAssignStmt(Stmt):
    name: str = ""              # incluye $
    expr: Expr = None
    declare: bool = False       # True si venía de VAR


@dataclass
class IfStmt(Stmt):
    branches: list = field(default_factory=list)   # [(expr, [stmts]), …]
    else_body: list = field(default_factory=list)


@dataclass
class WhileStmt(Stmt):
    cond: Expr = None
    body: list = field(default_factory=list)


@dataclass
class FunctionDefStmt(Stmt):
    name: str = ""
    body: list = field(default_factory=list)


@dataclass
class CallStmt(Stmt):
    name: str = ""


@dataclass
class ReturnStmt(Stmt):
    expr: Expr = None


@dataclass
class RepeatStmt(Stmt):
    """Legado DS 1.0: repite n veces la instrucción de inyección anterior."""
    count: Expr = None
    target_index: int = -1      # índice de la sentencia anterior repetible


@dataclass
class RandomCharStmt(Stmt):
    """RANDOM_LOWERCASE_LETTER, RANDOM_UPPERCASE_LETTER, RANDOM_LETTER,
    RANDOM_NUMBER, RANDOM_SPECIAL, RANDOM_CHAR."""
    char_kind: str = ""


@dataclass
class DeviceOpStmt(Stmt):
    """Comandos específicos del dispositivo Hak5 (ATTACKMODE, LED_*, botón…).

    Se aceptan (compatibilidad de sintaxis) pero en entorno virtual son
    no-op con advertencia: nunca se simula su efecto."""
    command: str = ""
    args: str = ""


@dataclass
class WaitForStmt(Stmt):
    """WAIT_FOR_CAPS_ON/OFF/CHANGE, _NUM_, _SCROLL_, WAIT_FOR_BUTTON_PRESS."""
    wait_kind: str = ""


@dataclass
class StopStmt(Stmt):
    pass


@dataclass
class RestartStmt(Stmt):
    pass


@dataclass
class ResetStmt(Stmt):
    pass


@dataclass
class Program:
    statements: list = field(default_factory=list)
    functions: dict = field(default_factory=dict)
    file: str = "<payload>"
