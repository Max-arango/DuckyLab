"""Lexer de DuckyScript.

Lenguaje orientado a líneas: cada línea es una instrucción. El lexer
tokeniza una línea y conserva línea y columna de cada token. Los comandos
de texto (STRING/STRINGLN) se manejan a partir del texto crudo de la línea
en el parser (no se tokenizan, porque su argumento es literal).

Token: (tipo, valor, línea, columna).
Tipos: WORD, VAR, CONST, NUMBER, OP, EOL.
"""
from __future__ import annotations

from dataclasses import dataclass
import re

from .errors import DuckyLexerError

VAR_RE = re.compile(r"\$[A-Za-z_][A-Za-z0-9_]*")
CONST_RE = re.compile(r"#[A-Za-z_][A-Za-z0-9_]*")
NUM_RE = re.compile(r"\d+")
WORD_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
OPS = ("==", "!=", "<=", ">=", "&&", "||", ">>", "<<",
       "+", "-", "*", "/", "%", "^", "<", ">", "&", "|", "(", ")", ",", "=")


@dataclass(frozen=True)
class Token:
    type: str
    value: str
    line: int
    col: int

    def to_dict(self) -> dict:
        return {"type": self.type, "value": self.value,
                "line": self.line, "col": self.col}


def tokenize_line(text: str, line_no: int, file: str = "<payload>") -> list[Token]:
    """Tokeniza una línea de código (sin comentarios ni sustituciones)."""
    tokens: list[Token] = []
    i, n = 0, len(text)
    while i < n:
        ch = text[i]
        if ch in " \t":
            i += 1
            continue
        col = i + 1
        m = VAR_RE.match(text, i)
        if m:
            tokens.append(Token("VAR", m.group(0), line_no, col))
            i = m.end()
            continue
        m = CONST_RE.match(text, i)
        if m:
            tokens.append(Token("CONST", m.group(0), line_no, col))
            i = m.end()
            continue
        m = NUM_RE.match(text, i)
        if m:
            tokens.append(Token("NUMBER", m.group(0), line_no, col))
            i = m.end()
            continue
        m = WORD_RE.match(text, i)
        if m:
            tokens.append(Token("WORD", m.group(0), line_no, col))
            i = m.end()
            continue
        matched = False
        for op in OPS:
            if text.startswith(op, i):
                tokens.append(Token("OP", op, line_no, col))
                i += len(op)
                matched = True
                break
        if not matched:
            raise DuckyLexerError(
                f"carácter no reconocido: {ch!r}", line=line_no, col=col, file=file,
                code="DUCKY-L001")
    tokens.append(Token("EOL", "", line_no, len(text) + 1))
    return tokens


def tokenize(source: str, file: str = "<payload>") -> list[list[Token]]:
    """Tokeniza el programa completo (una lista de tokens por línea)."""
    return [tokenize_line(line, idx + 1, file)
            for idx, line in enumerate(source.splitlines())]
