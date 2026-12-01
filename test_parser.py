"""Tests del parser: gramática DS3, bloques, errores con línea/columna."""
import pytest

from duckylab_engine.parser import parse_program
from duckylab_engine.errors import DuckySyntaxError
from duckylab_engine import ast_nodes as A


def _program(code):
    return parse_program(code)


def test_string_and_delay():
    prog = _program("STRING hola\nDELAY 100")
    assert isinstance(prog.statements[0], A.TextStmt)
    assert prog.statements[0].text == "hola"
    assert isinstance(prog.statements[1], A.DelayStmt)
    assert prog.statements[1].ms.value == 100


def test_combo_ctrl_alt_delete():
    prog = _program("CTRL ALT DELETE")
    node = prog.statements[0]
    assert isinstance(node, A.ComboStmt)
    assert node.modifiers == ("CTRL", "ALT")
    assert node.key == "DELETE"


def test_gui_r_lowercase_key():
    node = _program("GUI r").statements[0]
    assert node.modifiers == ("GUI",) and node.key == "R"


def test_modifier_only_line_legacy():
    node = _program("SHIFT").statements[0]
    assert node.modifiers == ("SHIFT",) and node.key == ""


def test_stringln_block_preserves_lines_and_strips_tab():
    code = "STRINGLN\n\techo uno\n\techo dos\nEND_STRINGLN"
    node = _program(code).statements[0]
    assert node.text == "echo uno\necho dos"


def test_string_block_collapses():
    code = "STRING\n  uno\n  dos\nEND_STRING"
    node = _program(code).statements[0]
    assert node.text == "uno dos"


def test_rem_and_rem_block():
    code = "REM comentario\nREM_BLOCK\nbloque largo\ncon lineas\nEND_REM\nSTRING x"
    prog = _program(code)
    assert len(prog.statements) == 1


def test_define_substitution():
    code = "DEFINE #MSG Hola mundo\nSTRING #MSG"
    prog = _program(code)
    assert prog.statements[0].text == "Hola mundo"


def test_if_else_if_else():
    code = ("IF ( $X > 5 ) THEN\nSTRING alto\nELSE IF ( $X > 2 ) THEN\n"
            "STRING medio\nELSE\nSTRING bajo\nEND_IF")
    node = _program(code).statements[0]
    assert isinstance(node, A.IfStmt)
    assert len(node.branches) == 2
    assert node.else_body


def test_nested_if():
    code = ("IF ( $A == 1 ) THEN\nIF ( $B == 2 ) THEN\nSTRING ok\n"
            "END_IF\nEND_IF")
    node = _program(code).statements[0]
    inner = node.branches[0][1][0]
    assert isinstance(inner, A.IfStmt)


def test_while_function_return():
    code = ("FUNCTION F()\nRETURN 1\nEND_FUNCTION\nVAR $I = 0\n"
            "WHILE ( $I < 2 )\n$I = ( $I + 1 )\nEND_WHILE\nF()")
    prog = _program(code)
    kinds = [s.kind for s in prog.statements]
    assert "FunctionDefStmt" in kinds and "WhileStmt" in kinds
    assert isinstance(prog.statements[-1], A.CallStmt)


def test_error_unknown_command_with_line():
    with pytest.raises(DuckySyntaxError) as e:
        _program("STRINGLN ok\nTIPEx hola")
    d = e.value.to_dict()
    assert d["line"] == 2 and d["col"] == 1 and d["code"] == "DUCKY-S002"


def test_error_unterminated_while():
    with pytest.raises(DuckySyntaxError) as e:
        _program("WHILE ( $X > 1 )\nSTRING x")
    assert e.value.to_dict()["code"] == "DUCKY-S010"


def test_error_missing_parens_if():
    with pytest.raises(DuckySyntaxError) as e:
        _program("IF $X > 1 THEN\nSTRING x\nEND_IF")
    assert e.value.to_dict()["code"] == "DUCKY-S004"


def test_error_unknown_key_in_combo():
    with pytest.raises(DuckySyntaxError) as e:
        _program("CTRL TECLAFANTASMA")
    assert "TECLAFANTASMA" in e.value.to_dict()["message"]


def test_repeat_requires_previous_injection():
    with pytest.raises(DuckySyntaxError):
        _program("DELAY 100\nVAR $X = 1\nREPEAT 3")
    prog = _program("STRINGLN hola\nREPEAT 2")
    assert isinstance(prog.statements[1], A.RepeatStmt)


def test_hold_release_and_lock():
    prog = _program("HOLD SHIFT\nCAPSLOCK\nRELEASE SHIFT\nNUMLOCK")
    kinds = [s.kind for s in prog.statements]
    assert kinds == ["HoldStmt", "LockKeyStmt", "ReleaseStmt", "LockKeyStmt"]


def test_random_commands_parse():
    code = ("RANDOM_LOWERCASE_LETTER\nRANDOM_UPPERCASE_LETTER\nRANDOM_LETTER\n"
            "RANDOM_NUMBER\nRANDOM_SPECIAL\nRANDOM_CHAR")
    prog = _program(code)
    assert len(prog.statements) == 6
    assert all(s.kind == "RandomCharStmt" for s in prog.statements)


def test_device_commands_accepted():
    prog = _program("ATTACKMODE HID STORAGE\nLED_G\nWAIT_FOR_BUTTON_PRESS")
    assert all(s.kind == "DeviceOpStmt" for s in prog.statements[:-1])


def test_expression_precedence_and_pow():
    code = "VAR $R = ( 2 ^ 3 + 1 )"
    node = _program(code).statements[0]
    assert isinstance(node.expr, A.BinOpExpr)
    assert node.expr.op == "+"
    assert isinstance(node.expr.left, A.BinOpExpr)
    assert node.expr.left.op == "^"


def test_internal_var_assignment():
    prog = _program("$_JITTER_ENABLED = TRUE\nVAR $X = $_RANDOM_INT")
    assert prog.statements[0].name == "$_JITTER_ENABLED"
