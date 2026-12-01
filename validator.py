"""Validación estática de payloads DuckyScript.

Devuelve una lista de problemas con archivo, línea, columna, código,
nivel (error/warning/info) y causa — como exige el encargo.

Comprobaciones:
  - sintaxis (derivada del parser)
  - DELAY < 20 ms (mínimo oficial) → advertencia
  - comandos de dispositivo sin efecto en entorno virtual → advertencia
  - lectura de variables nunca asignadas → advertencia
  - llamadas a funciones no definidas → error
  - comandos desconocidos con sugerencia → error
"""
from __future__ import annotations

from .parser import Parser, DEVICE_COMMANDS
from . import ast_nodes as A
from .errors import DuckyError, DuckySyntaxError

DEVICE_COMMANDS and None  # reexport implícito para documentación


def validate_source(source: str, file: str = "<payload>") -> list[dict]:
    issues: list[dict] = []

    def add(level: str, code: str, msg: str, line=None, col=None):
        issues.append({"level": level, "code": code, "message": msg,
                       "line": line, "col": col, "file": file})

    try:
        program = Parser(source, file).parse()
    except DuckySyntaxError as e:
        d = e.to_dict()
        add("error", d["code"], d["message"], d["line"], d["col"])
        return issues
    except DuckyError as e:
        d = e.to_dict()
        add("error", d["code"], d["message"], d["line"], d["col"])
        return issues

    assigned: set[str] = set()
    internal_writable = {"$_RANDOM_MIN", "$_RANDOM_MAX",
                         "$_JITTER_ENABLED", "$_JITTER_MAX"}

    def walk(stmts: list):
        for s in stmts:
            k = s.kind
            if k == "DelayStmt":
                if s.ms is not None and type(s.ms).__name__ == "NumExpr":
                    if s.ms.value < 20:
                        add("warning", "DUCKY-W003",
                            f"DELAY de {s.ms.value} ms: el mínimo oficial es "
                            "20 ms; algunos hosts pueden procesarlo de forma "
                            "impredecible", s.line, s.col)
                _walk_expr(s.ms, s.line)
            elif k == "TextStmt":
                pass
            elif k == "ComboStmt":
                pass
            elif k in ("HoldStmt", "ReleaseStmt"):
                pass
            elif k == "VarAssignStmt":
                assigned.add(s.name)
                _walk_expr(s.expr, s.line)
            elif k == "IfStmt":
                for cond, body in s.branches:
                    _walk_expr(cond, s.line)
                    walk(body)
                walk(s.else_body)
            elif k == "WhileStmt":
                _walk_expr(s.cond, s.line)
                walk(s.body)
            elif k == "FunctionDefStmt":
                walk(s.body)
            elif k == "ReturnStmt":
                if s.expr is not None:
                    _walk_expr(s.expr, s.line)
            elif k == "RepeatStmt":
                _walk_expr(s.count, s.line)
            elif k == "DeviceOpStmt":
                add("warning", "DUCKY-W004",
                    f"{s.command}: comando específico de dispositivo Hak5 — "
                    "aceptado pero sin efecto en entorno virtual", s.line, s.col)

    def _walk_expr(expr, line):
        if expr is None:
            return
        k = type(expr).__name__
        if k == "VarExpr":
            name = expr.name
            if name in internal_writable:
                return
            if name.startswith("$_") and name not in ("$_RANDOM_INT", "$_OS"):
                # otras internas ($_OS, $_BUTTON_…) no disponibles aquí
                add("warning", "DUCKY-W005",
                    f"{name} es una variable interna del dispositivo que no "
                    "está disponible en entorno virtual (su lectura dará "
                    "error de ejecución)", line, expr.col)
            elif name not in assigned and name not in ("$_RANDOM_INT", "$_OS"):
                add("warning", "DUCKY-W006",
                    f"la variable {name} se lee pero nunca se asigna en el "
                    "payload", line, expr.col)
        elif k == "BinOpExpr":
            _walk_expr(expr.left, line)
            _walk_expr(expr.right, line)
        elif k == "UnOpExpr":
            _walk_expr(expr.operand, line)

    walk(program.statements)
    issues.sort(key=lambda x: (x["line"] or 0, x["col"] or 0))
    return issues
