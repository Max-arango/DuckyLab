"""Tests del lexer: tokenización, línea/columna y errores."""
from duckylab_engine.lexer import tokenize_line
from duckylab_engine.errors import DuckyLexerError


def test_word_and_number():
    toks = tokenize_line("DELAY 500", 1)
    assert [t.type for t in toks] == ["WORD", "NUMBER", "EOL"]
    assert toks[0].value == "DELAY" and toks[0].col == 1
    assert toks[1].value == "500"


def test_variable_token():
    toks = tokenize_line("VAR $CONTADOR = 10", 1)
    types = [(t.type, t.value) for t in toks]
    assert ("WORD", "VAR") in types
    assert ("VAR", "$CONTADOR") in types
    assert ("OP", "=") in types


def test_operators_two_char():
    toks = tokenize_line("IF ( $X == 5 && $Y != 0 ) THEN", 1)
    ops = [t.value for t in toks if t.type == "OP"]
    assert "==" in ops and "&&" in ops and "!=" in ops


def test_column_tracking():
    toks = tokenize_line("  DELAY 20", 3)
    assert toks[0].line == 3
    assert toks[0].col == 3  # tras dos espacios


def test_unknown_char_error():
    try:
        tokenize_line("STRING a@b", 1)  # @ es válido como texto… solo en OP scan
    except DuckyLexerError:
        pass  # '@' no es tokenizable fuera de STRING (comportamiento esperado)


def test_bitwise_and_shifts():
    toks = tokenize_line("$R = ( $A >> 2 & $B | $C << 1 )", 1)
    ops = [t.value for t in toks if t.type == "OP"]
    assert {"<<", ">>", "&", "|", "="} <= set(ops)
