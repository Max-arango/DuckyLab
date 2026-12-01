"""Parser de DuckyScript → AST.

Gramática orientada a líneas conforme a la especificación pública de
DuckyScript 3.0 (documentation.hak5.org, referencia rápida oficial,
consultada 2026-12-01):

  STRING [texto] / STRINGLN [texto]      (+ bloques STRING…END_STRING,
                                          STRINGLN…END_STRINGLN)
  DELAY n                                (mínimo oficial: 20 ms)
  modificadores: CTRL/CONTROL, SHIFT, ALT, GUI/WINDOWS, COMMAND, OPTION
  teclas: ENTER SPACE TAB ESC(ape) BACKSPACE DEL(ete) UP/DOWN/LEFT/RIGHT
          (+alias *ARROW) PAGEUP PAGEDOWN HOME END INSERT PRINTSCREEN
          MENU/APP PAUSE BREAK F1..F12
  CAPSLOCK / NUMLOCK / SCROLLOCK
  HOLD k … RELEASE k · INJECT_MOD m…
  VAR $X = expr · $X = expr · DEFINE #N valor
  IF ( c ) THEN … ELSE IF … ELSE … END_IF · WHILE ( c ) … END_WHILE
  FUNCTION f() … END_FUNCTION · RETURN [expr] · llamada: f()
  RANDOM_LOWERCASE_LETTER / RANDOM_UPPERCASE_LETTER / RANDOM_LETTER /
  RANDOM_NUMBER / RANDOM_SPECIAL / RANDOM_CHAR
  STOP_PAYLOAD · RESTART_PAYLOAD · RESET
  WAIT_FOR_CAPS_ON/OFF/CHANGE · WAIT_FOR_NUM_* · WAIT_FOR_SCROLL_*
  WAIT_FOR_BUTTON_PRESS
  REM · REM_BLOCK … END_REM
  REPEAT n  (legado DuckyScript 1.0; no aparece en la referencia rápida DS3)

Los comandos específicos de dispositivo (ATTACKMODE, LED_*, botón, exfil,
SAVEKEYS/MATCH de Key Croc…) se aceptan sintácticamente y se marcan como
DeviceOpStmt (no-op en entorno virtual con advertencia).
"""
from __future__ import annotations

import difflib
import re

from . import ast_nodes as A
from .errors import DuckySyntaxError
from .lexer import Token, tokenize_line

# ------------------------------------------------------------------ léxico base
MODIFIER_ALIASES = {
    "CTRL": "CTRL", "CONTROL": "CTRL",
    "SHIFT": "SHIFT",
    "ALT": "ALT",
    "GUI": "GUI", "WINDOWS": "GUI", "COMMAND": "GUI",
    "OPTION": "ALT",
}

KEY_ALIASES = {
    "ENTER": "ENTER", "SPACE": "SPACE", "TAB": "TAB",
    "ESC": "ESC", "ESCAPE": "ESC",
    "BACKSPACE": "BACKSPACE", "BS": "BACKSPACE",
    "DELETE": "DELETE", "DEL": "DELETE",
    "UP": "UP", "UPARROW": "UP", "DOWN": "DOWN", "DOWNARROW": "DOWN",
    "LEFT": "LEFT", "LEFTARROW": "LEFT", "RIGHT": "RIGHT", "RIGHTARROW": "RIGHT",
    "PAGEUP": "PAGEUP", "PAGEDOWN": "PAGEDOWN",
    "HOME": "HOME", "END": "END", "INSERT": "INSERT",
    "PRINTSCREEN": "PRINTSCREEN",
    "MENU": "MENU", "APP": "MENU",
    "PAUSE": "PAUSE", "BREAK": "BREAK",
}
KEY_ALIASES.update({f"F{i}": f"F{i}" for i in range(1, 13)})
# letras y dígitos como teclas (p. ej. GUI r, CTRL a) — normalizadas a mayúscula
KEY_ALIASES.update({ch: ch.upper() for ch in "abcdefghijklmnopqrstuvwxyz"})
KEY_ALIASES.update({ch.upper(): ch.upper()
                    for ch in "abcdefghijklmnopqrstuvwxyz"})
KEY_ALIASES.update({d: d for d in "0123456789"})

LOCK_KEYS = ("CAPSLOCK", "NUMLOCK", "SCROLLOCK")

RANDOM_COMMANDS = {
    "RANDOM_LOWERCASE_LETTER": "lower",
    "RANDOM_UPPERCASE_LETTER": "upper",
    "RANDOM_LETTER": "letter",
    "RANDOM_NUMBER": "number",
    "RANDOM_SPECIAL": "special",
    "RANDOM_CHAR": "char",
}

WAIT_FOR_COMMANDS = {
    "WAIT_FOR_CAPS_ON": "caps_on", "WAIT_FOR_CAPS_OFF": "caps_off",
    "WAIT_FOR_CAPS_CHANGE": "caps_change",
    "WAIT_FOR_NUM_ON": "num_on", "WAIT_FOR_NUM_OFF": "num_off",
    "WAIT_FOR_NUM_CHANGE": "num_change",
    "WAIT_FOR_SCROLL_ON": "scroll_on", "WAIT_FOR_SCROLL_OFF": "scroll_off",
    "WAIT_FOR_SCROLL_CHANGE": "scroll_change",
    "WAIT_FOR_BUTTON_PRESS": "button",
}

# Comandos específicos de dispositivo Hak5: sintaxis aceptada, efecto nulo
# en entornos virtuales. (Ver docs/04-duckyscript-soporte.md)
DEVICE_COMMANDS = {
    "ATTACKMODE", "SAVE_ATTACKMODE", "RESTORE_ATTACKMODE",
    "LED_OFF", "LED_R", "LED_G", "LED_SETUP",
    "DISABLE_BUTTON", "ENABLE_BUTTON",
    "HIDE_PAYLOAD", "RESTORE_PAYLOAD",
    "SAVE_HOST_KEYBOARD_LOCK_STATE", "RESTORE_HOST_KEYBOARD_LOCK_STATE",
    "EXFIL", "SAVEKEYS", "MATCH", "QUACK",  # QUACK/SWAP: solo dispositivos con SD
}

REPEATABLE_PREVIOUS = {"TextStmt", "ComboStmt", "DelayStmt", "RandomCharStmt"}

FUNC_DEF_RE = re.compile(r"^\s*FUNCTION\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(")


class Parser:
    def __init__(self, source: str, file: str = "<payload>"):
        self.source = source
        self.file = file
        self.defines: dict[str, str] = {}
        self._block_stack: list[dict] = []
        self._statements = A.Program(file=file)

    # ------------------------------------------------------------- utilidades
    def _err(self, msg: str, line: int, col: int = 1, code: str = "DUCKY-S001"):
        return DuckySyntaxError(msg, line=line, col=col, file=self.file, code=code)

    def _suggest(self, word: str) -> str:
        candidates = (list(MODIFIER_ALIASES) + list(KEY_ALIASES)
                      + list(RANDOM_COMMANDS) + list(WAIT_FOR_COMMANDS)
                      + list(DEVICE_COMMANDS)
                      + ["STRING", "STRINGLN", "DELAY", "VAR", "IF", "WHILE",
                         "FUNCTION", "RETURN", "REPEAT", "HOLD", "RELEASE",
                         "INJECT_MOD", "STOP_PAYLOAD", "RESTART_PAYLOAD",
                         "RESET", "DEFINE", "END_STRING", "END_STRINGLN",
                         "END_IF", "END_WHILE", "END_FUNCTION", "END_BUTTON",
                         "REM", "REM_BLOCK", "ELSE"])
        match = difflib.get_close_matches(word.upper(), candidates, n=1, cutoff=0.6)
        return f" ¿quiso decir '{match[0]}'?" if match else ""

    # ---------------------------------------------------------- preprocesado
    def _preprocess(self) -> list[tuple[int, str]]:
        """Elimina comentarios, registra DEFINE y sustituye constantes #NAME."""
        out: list[tuple[int, str]] = []
        in_block = False
        block_buf: list[str] = []
        for idx, raw in enumerate(self.source.splitlines()):
            line_no = idx + 1
            stripped = raw.strip()
            if in_block:
                if stripped == "END_REM":
                    in_block = False
                else:
                    block_buf.append(raw)
                continue
            if stripped == "":
                continue
            if stripped.startswith("REM_BLOCK"):
                in_block = True
                block_buf = []
                continue
            if stripped.startswith("REM "):
                continue
            if stripped == "REM":
                continue
            first_word = stripped.split(None, 1)[0].upper()
            if first_word == "DEFINE":
                m = re.match(r"^DEFINE\s+(#[A-Za-z_][A-Za-z0-9_]*)\s+(.*)$", stripped)
                if not m:
                    raise self._err("sintaxis DEFINE: DEFINE #NOMBRE valor", line_no)
                self.defines[m.group(1)] = m.group(2)
                continue
            out.append((line_no, stripped))
        if in_block:
            raise self._err("REM_BLOCK sin END_REM", line_no=len(self.source.splitlines()),
                            code="DUCKY-S010")
        # Sustitución de constantes (después de registrar todas, como en la
        # compilación oficial: find-and-replace en tiempo de compilación)
        if self.defines:
            def _sub(text: str) -> str:
                for name, value in self.defines.items():
                    text = re.sub(re.escape(name) + r"(?![A-Za-z0-9_])", value, text)
                return text
            out = [(ln, _sub(t)) for ln, t in out]
        return out

    # ------------------------------------------------------------ bloques
    def _push_block(self, node, kind: str):
        body = getattr(node, "body", None)
        self._block_stack.append({"node": node, "kind": kind,
                                  "body": body if isinstance(body, list) else None})

    def _current_body(self) -> list:
        if not self._block_stack:
            return self._statements.statements
        top = self._block_stack[-1]
        if top["body"] is None:
            raise self._err(f"{top['kind']} incompleto", line=top["node"].line)
        return top["body"]

    # --------------------------------------------------------------- parse
    def parse(self) -> A.Program:
        # Primera pasada: nombres de funciones (permite llamadas adelantadas)
        function_names: set[str] = set()
        for _, text in self._preprocess():
            m = FUNC_DEF_RE.match(text)
            if m:
                function_names.add(m.group(1))
        self._function_names = function_names

        lines = self._preprocess()
        i = 0
        while i < len(lines):
            line_no, text = lines[i]
            consumed = self._parse_line(text, line_no, lines, i)
            i += consumed
        if self._block_stack:
            top = self._block_stack[-1]
            raise self._err(f"bloque {top['kind']} sin cerrar (falta END_…)",
                            line=top["node"].line, code="DUCKY-S010")
        self._statements.functions = {name: None for name in function_names}
        return self._statements

    def _parse_line(self, text: str, line_no: int, lines, i: int) -> int:
        """Parsea una línea; devuelve cuántas líneas consumió (bloques)."""
        parts = text.split(None, 1)
        cmd = parts[0].upper()
        rest = parts[1] if len(parts) > 1 else ""
        col = len(text) - len(text.lstrip()) + 1
        # "ELSE IF ( c ) THEN" tiene dos palabras clave: detectarlas aquí,
        # porque cmd solo contiene la primera palabra.
        if cmd == "ELSE" and re.match(r"^ELSE\s+IF\b", text, re.IGNORECASE):
            cmd = "ELSE IF"

        # ---- comentarios ya filtrados; texto literal ----
        if cmd in ("STRING", "STRINGLN"):
            return self._parse_string(cmd, rest, line_no, lines, i)

        if cmd == "DELAY":
            expr = self._parse_single_expr(rest, line_no, col)
            self._current_body().append(A.DelayStmt(line=line_no, col=col, ms=expr))
            return 1

        if cmd == "VAR" or text.lstrip().startswith("$"):
            return self._parse_assignment(text, line_no, col)

        if cmd in ("IF", "ELSE", "ELSE IF") or cmd == "END_IF":
            return self._parse_if(text, cmd, line_no, col)

        if cmd == "WHILE":
            expr, t, c = self._parse_cond("WHILE", rest, line_no, col)
            node = A.WhileStmt(line=line_no, col=col, cond=expr)
            self._current_body().append(node)
            self._push_block(node, "WHILE")
            return 1
        if cmd == "END_WHILE":
            self._pop_block("WHILE", line_no, col)
            return 1

        if cmd == "FUNCTION":
            m = re.match(r"^FUNCTION\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(\s*\)\s*$", text)
            if not m:
                raise self._err("sintaxis: FUNCTION nombre()", line_no, col)
            node = A.FunctionDefStmt(line=line_no, col=col, name=m.group(1))
            self._current_body().append(node)
            self._push_block(node, "FUNCTION")
            return 1
        if cmd == "END_FUNCTION":
            self._pop_block("FUNCTION", line_no, col)
            return 1

        if cmd == "RETURN":
            expr = self._parse_single_expr(rest, line_no, col) if rest.strip() else None
            self._current_body().append(A.ReturnStmt(line=line_no, col=col, expr=expr))
            return 1

        if cmd == "REPEAT":
            expr = self._parse_single_expr(rest, line_no, col)
            body = self._current_body()
            target_index = len(body) - 1
            if target_index < 0 or body[target_index].kind not in REPEATABLE_PREVIOUS:
                raise self._err(
                    "REPEAT requiere una instrucción de inyección previa "
                    "(STRING, STRINGLN, combo, DELAY o RANDOM_*)",
                    line_no, col, code="DUCKY-S006")
            body.append(A.RepeatStmt(line=line_no, col=col, count=expr,
                                     target_index=target_index))
            return 1

        if cmd in RANDOM_COMMANDS:
            if rest.strip():
                raise self._err(f"{cmd} no lleva argumentos", line_no, col)
            self._current_body().append(A.RandomCharStmt(line=line_no, col=col,
                                                         char_kind=RANDOM_COMMANDS[cmd]))
            return 1

        if cmd == "HOLD" or cmd == "RELEASE":
            key = rest.strip().upper()
            self._check_key_or_mod(key, line_no, col)
            node = (A.HoldStmt(line=line_no, col=col, key=key) if cmd == "HOLD"
                    else A.ReleaseStmt(line=line_no, col=col, key=key))
            self._current_body().append(node)
            return 1

        if cmd in LOCK_KEYS:
            if rest.strip():
                raise self._err(f"{cmd} no lleva argumentos", line_no, col)
            self._current_body().append(A.LockKeyStmt(line=line_no, col=col, key=cmd))
            return 1

        if cmd == "INJECT_MOD":
            mods = self._parse_modifier_list(rest, line_no, col)
            self._current_body().append(A.ComboStmt(line=line_no, col=col,
                                                    modifiers=mods, key=""))
            return 1

        if cmd == "STOP_PAYLOAD":
            self._current_body().append(A.StopStmt(line=line_no, col=col))
            return 1
        if cmd == "RESTART_PAYLOAD":
            self._current_body().append(A.RestartStmt(line=line_no, col=col))
            return 1
        if cmd == "RESET":
            self._current_body().append(A.ResetStmt(line=line_no, col=col))
            return 1

        if cmd in WAIT_FOR_COMMANDS:
            self._current_body().append(A.WaitForStmt(line=line_no, col=col,
                                                      wait_kind=WAIT_FOR_COMMANDS[cmd]))
            return 1

        if cmd == "BUTTON_DEF":
            node = A.DeviceOpStmt(line=line_no, col=col, command="BUTTON_DEF")
            self._current_body().append(node)
            # el cuerpo del botón no se ejecuta en entorno virtual: se salta
            depth = 1
            j = i + 1
            while j < len(lines) and depth > 0:
                w = lines[j][1].split(None, 1)[0].upper()
                if w == "BUTTON_DEF":
                    depth += 1
                elif w == "END_BUTTON":
                    depth -= 1
                j += 1
            if depth > 0:
                raise self._err("BUTTON_DEF sin END_BUTTON", line_no, col,
                                code="DUCKY-S010")
            return j - i

        if cmd in DEVICE_COMMANDS:
            self._current_body().append(A.DeviceOpStmt(line=line_no, col=col,
                                                       command=cmd, args=rest))
            return 1

        if cmd == "END_STRING" or cmd == "END_STRINGLN" or cmd == "END_BUTTON":
            raise self._err(f"{cmd} sin bloque abierto correspondiente",
                            line_no, col, code="DUCKY-S008")

        # llamada a función: NOMBRE()
        if re.match(r"^[A-Za-z_][A-Za-z0-9_]*\s*\(\s*\)\s*$", text):
            name = text.split("(")[0].strip()
            if name not in self._function_names:
                raise self._err(
                    f"llamada a función no definida: {name}()", line_no, col,
                    code="DUCKY-S007")
            self._current_body().append(A.CallStmt(line=line_no, col=col, name=name))
            return 1

        # combo de teclas / modificadores
        try:
            node = self._parse_combo(text, line_no, col)
            self._current_body().append(node)
            return 1
        except DuckySyntaxError as exc:
            # solo envolver como "comando no reconocido" si la PRIMERA palabra
            # no es ni modificador ni tecla; si no, propagar el error preciso
            first = text.split()[0].upper()
            if first not in MODIFIER_ALIASES and first not in KEY_ALIASES:
                raise self._err(
                    f"comando no reconocido: '{first}'.{self._suggest(first)}",
                    line_no, col, code="DUCKY-S002")
            raise

    # ------------------------------------------------------------- STRING
    def _parse_string(self, cmd: str, rest: str, line_no: int, lines, i: int) -> int:
        if rest.strip() == "":
            # bloque: STRING … END_STRING / STRINGLN … END_STRINGLN
            end = "END_STRING" if cmd == "STRING" else "END_STRINGLN"
            body_lines: list[str] = []
            j = i + 1
            while j < len(lines):
                t = lines[j][1]
                if t.strip() == end:
                    break
                body_lines.append(t)
                j += 1
            else:
                raise self._err(f"{cmd} sin {end}", line_no, code="DUCKY-S010")
            if cmd == "STRING":
                # oficial: colapsa líneas en una, sin saltos; se une con
                # espacio y se recorta (decisión documentada en docs/04)
                text = " ".join(l.strip() for l in body_lines if l.strip())
            else:
                # STRINGLN bloque: conserva saltos; elimina la primera
                # tabulación de cada línea (semántica oficial here-doc)
                text = "\n".join(
                    (l[1:] if l.startswith("\t") else l) for l in body_lines)
            self._current_body().append(A.TextStmt(line=line_no, col=1,
                                                   mode=cmd, text=text))
            return j - i + 1
        self._current_body().append(A.TextStmt(line=line_no, col=1, mode=cmd, text=rest))
        return 1

    # ----------------------------------------------------------- asignaciones
    def _parse_assignment(self, text: str, line_no: int, col: int) -> int:
        tokens = tokenize_line(text, line_no, self.file)
        idx = 0
        declare = False
        if tokens[0].type == "WORD" and tokens[0].value.upper() == "VAR":
            declare = True
            idx = 1
        if idx >= len(tokens) or tokens[idx].type != "VAR":
            raise self._err("se esperaba variable $NOMBRE", line_no, col)
        name = tokens[idx].value
        idx += 1
        if idx >= len(tokens) or tokens[idx].value != "=":
            raise self._err("se esperaba '=' en la asignación", line_no, col)
        idx += 1
        expr, idx2 = self._parse_expr_tokens(tokens, idx, line_no)
        if tokens[idx2].type != "EOL":
            raise self._err("símbolos inesperados tras la expresión",
                            line_no, tokens[idx2].col, code="DUCKY-S003")
        self._current_body().append(A.VarAssignStmt(line=line_no, col=col, name=name,
                                                    expr=expr, declare=declare))
        return 1

    def _parse_single_expr(self, text: str, line_no: int, col: int):
        expr, idx = self._parse_expr_tokens(tokenize_line(text, line_no, self.file),
                                            0, line_no)
        return expr

    def _parse_cond(self, kw: str, rest: str, line_no: int, col: int):
        """IF/WHILE exigen paréntesis: `WHILE ( cond )` / `IF ( cond ) THEN`."""
        text = rest.strip()
        if text.endswith("THEN"):
            text = text[:-4].strip()
        if not (text.startswith("(") and text.endswith(")")):
            raise self._err(f"sintaxis {kw} ( condición )", line_no, col,
                            code="DUCKY-S004")
        expr, _ = self._parse_expr_tokens(
            tokenize_line(text[1:-1], line_no, self.file), 0, line_no)
        return expr, None, None

    def _parse_if(self, text: str, cmd: str, line_no: int, col: int) -> int:
        stack = self._block_stack
        if cmd == "IF":
            rest = text[2:].strip()
            expr, _, _ = self._parse_cond("IF", rest, line_no, col)
            node = A.IfStmt(line=line_no, col=col, branches=[(expr, [])])
            self._current_body().append(node)
            self._push_block(node, "IF")
            self._block_stack[-1]["body"] = node.branches[0][1]
            return 1
        if not stack or stack[-1]["kind"] != "IF":
            raise self._err(f"{cmd} fuera de un bloque IF", line_no, col,
                            code="DUCKY-S005")
        node = stack[-1]["node"]
        if cmd == "END_IF":
            self._pop_block("IF", line_no, col)
            return 1
        if cmd == "ELSE":
            if stack[-1].get("in_else"):
                raise self._err("ELSE duplicado", line_no, col, code="DUCKY-S005")
            stack[-1]["in_else"] = True
            stack[-1]["body"] = node.else_body
            return 1
        # ELSE IF ( c ) THEN
        if stack[-1].get("in_else"):
            raise self._err("ELSE IF después de ELSE", line_no, col, code="DUCKY-S005")
        rest = text[len("ELSE IF"):].strip()
        expr, _, _ = self._parse_cond("ELSE IF", rest, line_no, col)
        node.branches.append((expr, []))
        stack[-1]["body"] = node.branches[-1][1]
        return 1

    def _pop_block(self, kind: str, line_no: int, col: int):
        if not self._block_stack or self._block_stack[-1]["kind"] != kind:
            expected = self._block_stack[-1]["kind"] if self._block_stack else "ninguno"
            raise self._err(
                f"{kind} sin bloque abierto (bloque abierto actual: {expected})",
                line_no, col, code="DUCKY-S009")
        self._block_stack.pop()

    # ------------------------------------------------------------- combos
    def _check_key_or_mod(self, token: str, line_no: int, col: int):
        up = token.upper()
        if up not in MODIFIER_ALIASES and up not in KEY_ALIASES:
            raise self._err(
                f"tecla o modificador desconocido: '{token}'.{self._suggest(token)}",
                line_no, col, code="DUCKY-S003")

    def _parse_modifier_list(self, rest: str, line_no: int, col: int) -> tuple:
        words = rest.split()
        if not words:
            raise self._err("INJECT_MOD exige al menos un modificador",
                            line_no, col, code="DUCKY-S004")
        mods = []
        for w in words:
            up = w.upper()
            if up not in MODIFIER_ALIASES:
                raise self._err(
                    f"modificador desconocido: '{w}'.{self._suggest(w)}",
                    line_no, col, code="DUCKY-S003")
            norm = MODIFIER_ALIASES[up]
            if norm not in mods:
                mods.append(norm)
        return tuple(mods)

    def _parse_combo(self, text: str, line_no: int, col: int) -> A.ComboStmt:
        tokens = tokenize_line(text, line_no, self.file)
        words = [t.value for t in tokens if t.type == "WORD"]
        if not words:
            raise self._err("instrucción vacía", line_no, col, code="DUCKY-S002")
        mods: list[str] = []
        key = ""
        for w in words:
            up = w.upper()
            if up in MODIFIER_ALIASES and key == "":
                norm = MODIFIER_ALIASES[up]
                if norm not in mods:
                    mods.append(norm)
            elif up in KEY_ALIASES:
                key = KEY_ALIASES[up]
            else:
                raise self._err(
                    f"tecla desconocida en combo: '{w}'.{self._suggest(w)}",
                    line_no, col, code="DUCKY-S003")
        return A.ComboStmt(line=line_no, col=col, modifiers=tuple(mods), key=key)

    # --------------------------------------------------------- expresiones
    # Precedencia (de menor a mayor): || · && · comparaciones · & | · << >>
    # · + - · * / % · ^ (exponente) · - unario. DS3 recomienda paréntesis
    # explícitos; el parser admite precedencia estándar además de paréntesis.
    _PREC = {"||": 1, "&&": 2, "==": 3, "!=": 3, "<": 3, ">": 3, "<=": 3,
             ">=": 3, "&": 4, "|": 4, "<<": 5, ">>": 5, "+": 6, "-": 6,
             "*": 7, "/": 7, "%": 7, "^": 8}

    def _parse_expr_tokens(self, tokens: list[Token], idx: int, line_no: int):
        expr, idx = self._parse_or(tokens, idx, line_no)
        return expr, idx

    def _binary_level(self, tokens, idx, line_no, ops, next_level):
        left, idx = next_level(tokens, idx, line_no)
        while (idx < len(tokens) and tokens[idx].type == "OP"
               and tokens[idx].value in ops):
            op = tokens[idx].value
            col = tokens[idx].col
            right, idx = next_level(tokens, idx + 1, line_no)
            left = A.BinOpExpr(line=line_no, col=col, op=op, left=left, right=right)
        return left, idx

    def _parse_or(self, t, idx, ln):
        return self._binary_level(t, idx, ln, ("||",), self._parse_and)

    def _parse_and(self, t, idx, ln):
        return self._binary_level(t, idx, ln, ("&&",), self._parse_cmp)

    def _parse_cmp(self, t, idx, ln):
        return self._binary_level(t, idx, ln,
                                  ("==", "!=", "<", ">", "<=", ">="),
                                  self._parse_bitor)

    def _parse_bitor(self, t, idx, ln):
        return self._binary_level(t, idx, ln, ("&", "|"), self._parse_shift)

    def _parse_shift(self, t, idx, ln):
        return self._binary_level(t, idx, ln, ("<<", ">>"), self._parse_add)

    def _parse_add(self, t, idx, ln):
        return self._binary_level(t, idx, ln, ("+", "-"), self._parse_mul)

    def _parse_mul(self, t, idx, ln):
        return self._binary_level(t, idx, ln, ("*", "/", "%"), self._parse_pow)

    def _parse_pow(self, t, idx, ln):
        left, idx = self._parse_unary(t, idx, ln)
        if idx < len(t) and t[idx].type == "OP" and t[idx].value == "^":
            col = t[idx].col
            right, idx = self._parse_pow(t, idx + 1, ln)  # asociativo derecha
            left = A.BinOpExpr(line=ln, col=col, op="^", left=left, right=right)
        return left, idx

    def _parse_unary(self, t, idx, ln):
        if idx < len(t) and t[idx].type == "OP" and t[idx].value == "-":
            col = t[idx].col
            operand, idx = self._parse_unary(t, idx + 1, ln)
            return A.UnOpExpr(line=ln, col=col, op="-", operand=operand), idx
        return self._parse_primary(t, idx, ln)

    def _parse_primary(self, t, idx, ln):
        if idx >= len(t) or t[idx].type == "EOL":
            raise self._err("expresión incompleta", ln, 1, code="DUCKY-S003")
        tok = t[idx]
        if tok.type == "NUMBER":
            return A.NumExpr(line=ln, col=tok.col, value=int(tok.value)), idx + 1
        if tok.type == "VAR":
            return A.VarExpr(line=ln, col=tok.col, name=tok.value), idx + 1
        if tok.type == "WORD" and tok.value.upper() in ("TRUE", "FALSE"):
            return A.BoolExpr(line=ln, col=tok.col,
                              value=tok.value.upper() == "TRUE"), idx + 1
        if tok.type == "WORD" and tok.value.upper() in A.OS_RESERVED:
            return A.OSNameExpr(line=ln, col=tok.col,
                                value=tok.value.upper()), idx + 1
        if tok.type == "OP" and tok.value == "(":
            expr, idx2 = self._parse_or(t, idx + 1, ln)
            if idx2 >= len(t) or t[idx2].value != ")":
                raise self._err("falta ')'", ln, tok.col, code="DUCKY-S003")
            return expr, idx2 + 1
        raise self._err(f"elemento inesperado en expresión: '{tok.value}'",
                        ln, tok.col, code="DUCKY-S003")


def parse_program(source: str, file: str = "<payload>") -> A.Program:
    return Parser(source, file).parse()
