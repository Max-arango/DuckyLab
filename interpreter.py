"""Intérprete de DuckyScript con soporte de depuración.

Ejecuta el AST producido por ``parser.Parser`` contra un inyector de
teclado (proveedor de escritorio simulado, de VM QEMU o de consola),
emitiendo eventos estructurados (timeline, pulsaciones, errores) a un
``sink`` y sincronizándose con un ``DebugController``.

Semántica según la referencia oficial de DuckyScript 3.0:
  - variables sin signo de 16 bits (0–65535) con envolvimiento
  - booleans TRUE/FALSE (0 = falso, distinto de cero = verdadero)
  - DELAY mínimo oficial 20 ms (advertencia si es menor; no se altera)
  - RANDOM_* inyectan caracteres; $_RANDOM_INT lee un entero aleatorio
  - comandos de dispositivo Hak5 (ATTACKMODE, LED_*, botón, exfil) se
    aceptan pero son no-op en entorno virtual con advertencia explícita
"""
from __future__ import annotations

import random
import time

from . import ast_nodes as A
from .debugger import DebugController
from .errors import (DuckyRuntimeError, LoopGuardExceeded, RestartPayload,
                     StopPayload)
from .keyboard import DUCKY_KEY_STROKES, MODIFIER_STROKES, map_char


class Injector:
    """Interfaz que implementan los proveedores de ejecución.

    El intérprete solo produce *eventos de teclado lógicos/físicos*; el
    proveedor decide dónde van (escritorio simulado, QMP de una VM…)."""

    def keystroke(self, stroke, line: int) -> None:
        raise NotImplementedError

    def combo(self, mods, key: str, line: int) -> None:
        raise NotImplementedError

    def hold(self, key: str, line: int) -> None:
        raise NotImplementedError

    def release(self, key: str, line: int) -> None:
        raise NotImplementedError

    def reset(self) -> None:
        """Vacía el búfer de pulsaciones (comando RESET)."""


class NullInjector(Injector):
    """Inyector nulo: acepta las pulsaciones sin enviarlas a ningún sitio.

    Útil para tests, validación temporal y uso del motor sin proveedor."""

    def keystroke(self, stroke, line: int) -> None:
        pass

    def combo(self, mods, key: str, line: int) -> None:
        pass

    def hold(self, key: str, line: int) -> None:
        pass

    def release(self, key: str, line: int) -> None:
        pass

    def reset(self) -> None:
        pass


class _ReturnSignal(Exception):
    def __init__(self, value):
        self.value = value


DEFAULTS = {
    "delay_scale": 1.0,          # 1.0 = tiempos reales; el simulador usa <1
    "max_loop_iterations": 100000,
    "max_recursion": 100,
    "max_restarts": 5,
    "os_name": "WINDOWS",        # $_OS disponible en el entorno virtual
}


class Interpreter:
    def __init__(self, program: A.Program, layout: str = "en-us",
                 injector: Injector | None = None, sink=None,
                 debugger: DebugController | None = None, options: dict | None = None):
        self.program = program
        self.layout = layout
        self.injector = injector if injector is not None else NullInjector()
        self.sink = sink            # objeto con emit(dict)
        self.dbg = debugger or DebugController(sink=sink)
        opts = dict(DEFAULTS)
        opts.update(options or {})
        self.delay_scale = float(opts["delay_scale"])
        self.max_loop = int(opts["max_loop_iterations"])
        self.max_recursion = int(opts["max_recursion"])
        self.max_restarts = int(opts["max_restarts"])
        self.os_name = str(opts["os_name"]).upper()

        self.vars: dict[str, int | bool] = {}
        self.internal: dict[str, int | bool] = {
            "$_RANDOM_MIN": 0, "$_RANDOM_MAX": 9,
            "$_JITTER_ENABLED": False, "$_JITTER_MAX": 20,
        }
        self.internal["$_OS"] = self.os_name
        self.lock_state = {"CAPSLOCK": False, "NUMLOCK": False, "SCROLLOCK": False}
        self.saved_lock_state: dict | None = None
        self.functions: dict[str, A.FunctionDefStmt] = {}
        self._depth = 0
        self._restarts = 0
        self.timeline: list[dict] = []

    # -------------------------------------------------------------- eventos
    def emit(self, event: dict) -> None:
        if self.sink is not None:
            self.sink.emit(event)

    def _warn(self, msg: str, line: int | None = None, code: str = "DUCKY-W001"):
        self.emit({"t": "log", "level": "warn", "msg": msg, "line": line,
                   "code": code})

    def vars_snapshot(self) -> dict:
        out = dict(self.vars)
        out.update({k: v for k, v in self.internal.items()})
        return out

    # ------------------------------------------------------------ ejecución
    def run(self) -> dict:
        """Ejecuta el programa. Devuelve el resultado de la ejecución."""
        self.functions = {}
        for stmt in self.program.statements:
            if stmt.kind == "FunctionDefStmt":
                self.functions[stmt.name] = stmt
        while True:
            try:
                self._run_block(self.program.statements, depth=0)
            except RestartPayload:
                self._restarts += 1
                if self._restarts > self.max_restarts:
                    raise DuckyRuntimeError(
                        f"RESTART_PAYLOAD excedido ({self.max_restarts} reinicios)",
                        code="DUCKY-R005")
                self.emit({"t": "log", "level": "info",
                           "msg": "RESTART_PAYLOAD: reiniciando payload"})
                self.vars.clear()
                continue
            except StopPayload:
                return {"result": "stopped", "timeline": self.timeline}
            return {"result": "completed", "timeline": self.timeline}

    def _run_block(self, stmts: list, depth: int):
        for stmt in stmts:
            self._execute(stmt, depth)

    def _execute(self, stmt: A.Stmt, depth: int):
        if self.dbg.state() == DebugController.STOPPED:
            raise StopPayload("payload detenido", line=stmt.line, code="DUCKY-R010")
        # sincronización debugger: breakpoints / pausa / step
        self.dbg.before_statement(stmt.line, depth)

        t0 = time.perf_counter()
        self.emit({"t": "statement_start", "line": stmt.line, "stmt": stmt.kind,
                   "depth": depth})
        try:
            self._dispatch(stmt, depth)
        except (StopPayload, RestartPayload, _ReturnSignal):
            elapsed = (time.perf_counter() - t0) * 1000
            self.emit({"t": "statement_end", "line": stmt.line,
                       "elapsed_ms": round(elapsed, 3)})
            raise
        except DuckyRuntimeError:
            raise
        elapsed = (time.perf_counter() - t0) * 1000
        event = {"t": "statement_end", "line": stmt.line,
                 "elapsed_ms": round(elapsed, 3)}
        self.emit(event)
        self.timeline.append({"line": stmt.line, "stmt": stmt.kind,
                              "elapsed_ms": round(elapsed, 3)})

    # ------------------------------------------------------------- despacho
    def _dispatch(self, stmt: A.Stmt, depth: int):
        k = stmt.kind
        if k == "DelayStmt":
            ms = int(self._eval(stmt.ms))
            self._sleep(ms, stmt.line)
        elif k == "TextStmt":
            self._type_text(stmt, depth)
        elif k == "ComboStmt":
            self._combo(stmt)
        elif k == "HoldStmt":
            self._check_key(stmt.key, stmt)
            self.injector.hold(stmt.key, stmt.line)
            self.emit({"t": "hold", "key": stmt.key, "line": stmt.line})
        elif k == "ReleaseStmt":
            self._check_key(stmt.key, stmt)
            self.injector.release(stmt.key, stmt.line)
            self.emit({"t": "release", "key": stmt.key, "line": stmt.line})
        elif k == "LockKeyStmt":
            self.lock_state[stmt.key] = not self.lock_state[stmt.key]
            self.injector.keystroke(DUCKY_KEY_STROKES[stmt.key], stmt.line)
            self.emit({"t": "lockkey", "key": stmt.key,
                       "state": self.lock_state[stmt.key], "line": stmt.line})
        elif k == "VarAssignStmt":
            value = self._eval(stmt.expr)
            self.set_var(stmt.name, value, stmt.line)
            self.emit({"t": "assign", "var": stmt.name,
                       "value": value, "line": stmt.line})
        elif k == "IfStmt":
            for cond, body in stmt.branches:
                if self._truthy(self._eval(cond)):
                    self._run_block(body, depth)
                    return
            if stmt.else_body:
                self._run_block(stmt.else_body, depth)
        elif k == "WhileStmt":
            self._while(stmt, depth)
        elif k == "FunctionDefStmt":
            pass  # ya registrada en run()
        elif k == "CallStmt":
            self._call(stmt.name, depth, stmt.line)
        elif k == "ReturnStmt":
            value = self._eval(stmt.expr) if stmt.expr is not None else True
            raise _ReturnSignal(value)
        elif k == "RepeatStmt":
            n = int(self._eval(stmt.count))
            if n < 0 or n > 65535:
                raise DuckyRuntimeError("REPEAT: cuenta fuera de 0–65535",
                                        line=stmt.line, code="DUCKY-R003")
            target = None
            # la sentencia objetivo está en el mismo bloque; buscarla
            body = self._find_body(stmt)
            if body is not None and 0 <= stmt.target_index < len(body):
                target = body[stmt.target_index]
            if target is None:
                raise DuckyRuntimeError("REPEAT: objetivo no encontrado",
                                        line=stmt.line, code="DUCKY-R004")
            for _ in range(n):
                self._dispatch(target, depth)
        elif k == "RandomCharStmt":
            self._random_char(stmt)
        elif k == "DeviceOpStmt":
            self._device_op(stmt)
        elif k == "WaitForStmt":
            self._wait_for(stmt)
        elif k == "StopStmt":
            raise StopPayload("STOP_PAYLOAD", line=stmt.line, code="DUCKY-R011")
        elif k == "RestartStmt":
            raise RestartPayload()
        elif k == "ResetStmt":
            self.injector.reset()
            self.emit({"t": "reset", "line": stmt.line})
        else:  # pragma: no cover
            raise DuckyRuntimeError(f"sentencia no soportada: {k}",
                                    line=stmt.line, code="DUCKY-R002")

    # -------------------------------------------------------------- bloques
    def _find_body(self, target: A.Stmt) -> list | None:
        """Localiza la lista que contiene una sentencia (para REPEAT)."""
        def walk(lst: list) -> list | None:
            if target in lst:
                return lst
            for s in lst:
                for attr in ("branches",):
                    if hasattr(s, attr) and getattr(s, attr):
                        for _, b in getattr(s, attr):
                            r = walk(b)
                            if r is not None:
                                return r
                if hasattr(s, "else_body") and s.else_body:
                    r = walk(s.else_body)
                    if r is not None:
                        return r
                if hasattr(s, "body") and isinstance(getattr(s, "body"), list):
                    r = walk(s.body)
                    if r is not None:
                        return r
            return None
        return walk(self.program.statements)

    def _while(self, stmt: A.WhileStmt, depth: int):
        iterations = 0
        while self._truthy(self._eval(stmt.cond)):
            iterations += 1
            if iterations > self.max_loop:
                raise LoopGuardExceeded(
                    f"WHILE superó {self.max_loop} iteraciones (guardia de "
                    "laboratorio contra bucles infinitos)", line=stmt.line,
                    code="DUCKY-R006")
            self._run_block(stmt.body, depth)

    def _call(self, name: str, depth: int, line: int):
        fn = self.functions.get(name)
        if fn is None:
            raise DuckyRuntimeError(f"función no definida: {name}()",
                                    line=line, code="DUCKY-R007")
        self._depth += 1
        if self._depth > self.max_recursion:
            self._depth = 0
            raise DuckyRuntimeError(
                f"recursión excesiva (> {self.max_recursion}) en {name}()",
                line=line, code="DUCKY-R008")
        try:
            self._run_block(fn.body, depth + 1)
        except _ReturnSignal as ret:
            return ret.value
        finally:
            self._depth -= 1

    # ------------------------------------------------------------ teclado
    def _check_key(self, key: str, stmt: A.Stmt):
        if key not in DUCKY_KEY_STROKES and key not in MODIFIER_STROKES:
            raise DuckyRuntimeError(f"tecla desconocida: {key}",
                                    line=stmt.line, code="DUCKY-R009")

    def _combo(self, stmt: A.ComboStmt):
        mods, key = stmt.modifiers, stmt.key
        for m in mods:
            if m not in MODIFIER_STROKES:
                raise DuckyRuntimeError(f"modificador desconocido: {m}",
                                        line=stmt.line, code="DUCKY-R009")
        if key and key not in DUCKY_KEY_STROKES:
            raise DuckyRuntimeError(f"tecla desconocida: {key}",
                                    line=stmt.line, code="DUCKY-R009")
        self.injector.combo(mods, key, stmt.line)
        self.emit({"t": "combo", "mods": list(mods), "key": key,
                   "line": stmt.line})

    def _type_text(self, stmt: A.TextStmt, depth: int):
        # STRINGLN en bloque: cada línea termina con ENTER
        if stmt.mode == "STRINGLN" and "\n" in stmt.text:
            lines = stmt.text.split("\n")
            for i, line_text in enumerate(lines):
                self._type_string(line_text, stmt.line)
                if i < len(lines) - 1 or stmt.mode == "STRINGLN":
                    self.injector.keystroke(DUCKY_KEY_STROKES["ENTER"], stmt.line)
                    self.emit({"t": "keystroke", "char": "\n", "key": "ENTER",
                               "strokes": [DUCKY_KEY_STROKES["ENTER"].to_dict()],
                               "line": stmt.line})
            return
        self._type_string(stmt.text, stmt.line)
        if stmt.mode == "STRINGLN":
            self.injector.keystroke(DUCKY_KEY_STROKES["ENTER"], stmt.line)
            self.emit({"t": "keystroke", "char": "\n", "key": "ENTER",
                       "strokes": [DUCKY_KEY_STROKES["ENTER"].to_dict()],
                       "line": stmt.line})

    def _type_string(self, text: str, line: int):
        for char in text:
            mapped = map_char(char, self.layout)
            if mapped is None:
                self._warn(
                    f"carácter '{char}' no existe en la distribución "
                    f"'{self.layout}': no se inyecta", line, "DUCKY-W002")
                self.emit({"t": "unmapped_char", "char": char,
                           "layout": self.layout, "line": line})
                continue
            self._jitter(line)
            for stroke in mapped.strokes:
                self.injector.keystroke(stroke, line)
            self.emit({"t": "keystroke", "char": char, "layout": self.layout,
                       "strokes": [s.to_dict() for s in mapped.strokes],
                       "line": line})

    def _jitter(self, line: int):
        if self.internal.get("$_JITTER_ENABLED") is True:
            try:
                jmax = int(self.internal.get("$_JITTER_MAX", 20))
            except (TypeError, ValueError):
                jmax = 20
            if jmax > 0:
                self._sleep(random.randint(0, jmax), line, silent=True)

    def _random_char(self, stmt: A.RandomCharStmt):
        kind = stmt.char_kind
        if kind == "lower":
            char = random.choice("abcdefghijklmnopqrstuvwxyz")
        elif kind == "upper":
            char = random.choice("ABCDEFGHIJKLMNOPQRSTUVWXYZ")
        elif kind == "letter":
            char = random.choice("abcdefghijklmnopqrstuvwxyz"
                                 "ABCDEFGHIJKLMNOPQRSTUVWXYZ")
        elif kind == "number":
            char = random.choice("0123456789")
        elif kind == "special":
            char = random.choice("!@#$%^&*()-_=+[]{};:,.<>?/\\|~`\"'")
        else:  # char
            char = random.choice("abcdefghijklmnopqrstuvwxyz"
                                 "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789")
        mapped = map_char(char, self.layout)
        if mapped is None:
            self._warn(f"RANDOM produjo '{char}', no existe en "
                       f"'{self.layout}': no se inyecta", stmt.line, "DUCKY-W002")
            self.emit({"t": "unmapped_char", "char": char,
                       "layout": self.layout, "line": stmt.line})
            return
        self._jitter(stmt.line)
        for stroke in mapped.strokes:
            self.injector.keystroke(stroke, stmt.line)
        self.emit({"t": "keystroke", "char": char, "random": True,
                   "layout": self.layout,
                   "strokes": [s.to_dict() for s in mapped.strokes],
                   "line": stmt.line})

    # ------------------------------------------------------------ delays
    def _sleep(self, ms: int, line: int, silent: bool = False):
        if ms < 20:
            self._warn(f"DELAY de {ms} ms: el mínimo oficial es 20 ms",
                       line, "DUCKY-W003")
        total = ms * self.delay_scale
        if not silent:
            self.emit({"t": "delay", "ms": ms, "scaled_ms": round(total, 3),
                       "line": line})
        end = time.perf_counter() + total / 1000.0
        while True:
            if self.dbg.state() == DebugController.STOPPED:
                raise StopPayload("payload detenido", line=line, code="DUCKY-R010")
            remaining = end - time.perf_counter()
            if remaining <= 0:
                return
            time.sleep(min(remaining, 0.025))

    # ----------------------------------------------------- dispositivo/wait
    def _device_op(self, stmt: A.DeviceOpStmt):
        msg = {
            "BUTTON_DEF":
                "BUTTON_DEF: bloque específico de dispositivo (botón físico "
                "del Rubber Ducky); el cuerpo no se ejecuta en entorno virtual",
        }.get(stmt.command,
              f"{stmt.command}: comando específico del dispositivo Hak5 — "
              "sin efecto en entorno virtual (no se simula su resultado)")
        self._warn(msg, stmt.line, "DUCKY-W004")
        self.emit({"t": "device_op_ignored", "command": stmt.command,
                   "args": stmt.args, "line": stmt.line})

    def _wait_for(self, stmt: A.WaitForStmt):
        kind = stmt.wait_kind
        state_map = {"caps": "CAPSLOCK", "num": "NUMLOCK", "scroll": "SCROLLOCK"}
        if kind == "button":
            self._warn("WAIT_FOR_BUTTON_PRESS: no hay botón físico en el "
                       "entorno virtual; continúa inmediatamente",
                       stmt.line, "DUCKY-W004")
            self.emit({"t": "wait_for", "kind": kind, "resolved": False,
                       "line": stmt.line})
            return
        base = kind.split("_")[0]
        condition = "_".join(kind.split("_")[1:])   # on / off / change
        key = state_map[base]
        current = self.lock_state[key]
        satisfied = ((condition == "on" and current)
                     or (condition == "off" and not current)
                     or condition == "change")
        if satisfied:
            self.emit({"t": "wait_for", "kind": kind, "resolved": True,
                       "line": stmt.line})
            return
        self._warn(f"WAIT_FOR_{base.upper()}_{condition.upper()}: no hay "
                   "observación de LEDs del host real en entorno virtual; "
                   "continúa inmediatamente", stmt.line, "DUCKY-W004")
        self.emit({"t": "wait_for", "kind": kind, "resolved": False,
                   "line": stmt.line})

    # ---------------------------------------------------------- expresiones
    def _truthy(self, value) -> bool:
        return bool(value) if isinstance(value, bool) else value != 0

    def _wrap16(self, value: int) -> int:
        # variables DS3: enteros sin signo de 16 bits (0–65535)
        return int(value) % 65536

    def get_var(self, name: str, line: int | None = None) -> int | bool:
        if name == "$_RANDOM_INT":
            lo = int(self.internal.get("$_RANDOM_MIN", 0))
            hi = int(self.internal.get("$_RANDOM_MAX", 9))
            if lo > hi:
                raise DuckyRuntimeError(
                    f"$_RANDOM_MIN ({lo}) > $_RANDOM_MAX ({hi})",
                    line=line, code="DUCKY-R012")
            return random.randint(lo, hi)
        if name in self.internal:
            return self.internal[name]
        if name in self.vars:
            return self.vars[name]
        raise DuckyRuntimeError(
            f"variable no declarada: {name} (declárala con VAR {name} = …)",
            line=line, code="DUCKY-R001")

    def set_var(self, name: str, value, line: int | None = None):
        if name == "$_RANDOM_INT":
            raise DuckyRuntimeError(
                "$_RANDOM_INT es de solo lectura (se calcula al leerla)",
                line=line, code="DUCKY-R013")
        if name in self.internal:
            if name not in ("$_RANDOM_MIN", "$_RANDOM_MAX",
                            "$_JITTER_ENABLED", "$_JITTER_MAX"):
                raise DuckyRuntimeError(
                    f"{name} es una variable interna de solo lectura",
                    line=line, code="DUCKY-R013")
            self.internal[name] = value
            return
        self.vars[name] = value

    def _eval(self, expr: A.Expr):
        k = expr.kind if hasattr(expr, "kind") else type(expr).__name__
        if k == "NumExpr":
            return self._wrap16(expr.value)
        if k == "BoolExpr":
            return expr.value
        if k == "VarExpr":
            return self.get_var(expr.name, expr.line)
        if k == "OSNameExpr":
            return expr.value
        if k == "UnOpExpr":
            return self._wrap16(-self._eval(expr.operand))
        if k == "BinOpExpr":
            return self._binop(expr)
        raise DuckyRuntimeError(f"expresión no soportada: {k}",
                                line=getattr(expr, "line", None),
                                code="DUCKY-R014")

    def _binop(self, expr: A.BinOpExpr):
        op = expr.op
        if op == "&&":
            return bool(self._truthy(self._eval(expr.left))
                        and self._truthy(self._eval(expr.right)))
        if op == "||":
            return bool(self._truthy(self._eval(expr.left))
                        or self._truthy(self._eval(expr.right)))
        left = self._eval(expr.left)
        right = self._eval(expr.right)
        if isinstance(left, str) or isinstance(right, str):
            # comparación de cadenas: solo == y != (p. ej. $_OS == LINUX)
            if op == "==":
                return left == right
            if op == "!=":
                return left != right
            raise DuckyRuntimeError(
                "las cadenas (nombres de SO) solo admiten == y !=",
                line=expr.line, col=expr.col, code="DUCKY-R018")
        li = int(bool(left)) if isinstance(left, bool) else int(left)
        ri = int(bool(right)) if isinstance(right, bool) else int(right)
        if op == "==":
            return li == ri
        if op == "!=":
            return li != ri
        if op == "<":
            return li < ri
        if op == ">":
            return li > ri
        if op == "<=":
            return li <= ri
        if op == ">=":
            return li >= ri
        if op == "+":
            return self._wrap16(li + ri)
        if op == "-":
            return self._wrap16(li - ri)
        if op == "*":
            return self._wrap16(li * ri)
        if op == "/":
            if ri == 0:
                raise DuckyRuntimeError("división por cero", line=expr.line,
                                        col=expr.col, code="DUCKY-R015")
            return self._wrap16(li // ri)
        if op == "%":
            if ri == 0:
                raise DuckyRuntimeError("módulo por cero", line=expr.line,
                                        col=expr.col, code="DUCKY-R016")
            return self._wrap16(li % ri)
        if op == "^":
            return self._wrap16(li ** ri)
        if op == "&":
            return self._wrap16(li & ri)
        if op == "|":
            return self._wrap16(li | ri)
        if op == "<<":
            return self._wrap16(li << ri)
        if op == ">>":
            return self._wrap16(li >> ri)
        raise DuckyRuntimeError(f"operador no soportado: {op}", line=expr.line,
                                col=expr.col, code="DUCKY-R017")
