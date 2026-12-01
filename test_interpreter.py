"""Tests del intérprete: semántica, eventos, timing y errores de ejecución."""
import pytest

from duckylab_engine import parse_program, Interpreter, EventCollector
from duckylab_engine.errors import (DuckyRuntimeError, LoopGuardExceeded,
                                    StopPayload)


class RecorderInjector:
    """Inyector de prueba: acumula pulsaciones físicas."""

    def __init__(self):
        self.strokes = []       # (hid, mods, xkb_key)
        self.combos = []
        self.holds = []
        self.releases = []

    def keystroke(self, stroke, line):
        self.strokes.append((stroke.hid, stroke.mods, stroke.xkb_key))

    def combo(self, mods, key, line):
        self.combos.append((tuple(mods), key))

    def hold(self, key, line):
        self.holds.append(key)

    def release(self, key, line):
        self.releases.append(key)

    def reset(self):
        pass


def run(code, layout="en-us", options=None):
    inj = RecorderInjector()
    sink = EventCollector()
    interp = Interpreter(parse_program(code), layout=layout, injector=inj,
                         sink=sink, options=options)
    result = interp.run()
    return interp, inj, sink, result


def test_string_types_chars_with_layout():
    interp, inj, sink, res = run("STRING hola")
    assert res["result"] == "completed"
    chars = "".join(e["char"] for e in sink.of_type("keystroke"))
    assert chars == "hola"
    assert len(inj.strokes) == 4


def test_stringln_adds_enter():
    interp, inj, sink, res = run("STRINGLN hola")
    chars = "".join(e["char"] for e in sink.of_type("keystroke"))
    assert chars == "hola\n"


def test_unmapped_char_warns_and_skips():
    interp, inj, sink, res = run("STRING ñ", layout="en-us")
    assert sink.of_type("unmapped_char")
    assert len(inj.strokes) == 0
    assert any(e["level"] == "warn" for e in sink.of_type("log"))


def test_spanish_layout_produces_n_tilde():
    interp, inj, sink, res = run("STRING ñ", layout="es-es")
    stroke = inj.strokes[0]
    assert stroke[2] == "SEMICOLON" and stroke[1] == ()   # tecla física ñ


def test_altgr_mapping_es_es():
    interp, inj, sink, res = run("STRING @", layout="es-es")
    assert inj.strokes[0][2] == "2" and "ALTGR" in inj.strokes[0][1]


def test_variables_wrap_16bit():
    interp, inj, sink, res = run("VAR $X = 65535\n$X = ( $X + 1 )")
    assert interp.vars["$X"] == 0


def test_while_and_if_flow():
    code = ("VAR $I = 0\nWHILE ( $I < 3 )\n$I = ( $I + 1 )\nEND_WHILE\n"
            "IF ( $I == 3 ) THEN\nSTRING ok\nEND_IF")
    interp, inj, sink, res = run(code)
    assert interp.vars["$I"] == 3
    assert "".join(e["char"] for e in sink.of_type("keystroke")) == "ok"


def test_else_branch_taken():
    code = "VAR $X = 1\nIF ( $X > 5 ) THEN\nSTRING alto\nELSE\nSTRING bajo\nEND_IF"
    interp, inj, sink, res = run(code)
    assert "".join(e["char"] for e in sink.of_type("keystroke")) == "bajo"


def test_function_call_and_return():
    code = "FUNCTION CINCO()\nRETURN 5\nEND_FUNCTION\nCINCO()\nSTRING fin"
    interp, inj, sink, res = run(code)
    assert "".join(e["char"] for e in sink.of_type("keystroke")) == "fin"


def test_undeclared_variable_is_runtime_error():
    with pytest.raises(DuckyRuntimeError) as e:
        run("VAR $B = ( $NADA + 1 )")
    assert e.value.to_dict()["code"] == "DUCKY-R001"


def test_undeclared_variable_line_reported():
    with pytest.raises(DuckyRuntimeError) as e:
        run("STRING a\nSTRING b\nIF ( $SINDECLARAR == 1 ) THEN\nSTRING x\nEND_IF")
    assert e.value.to_dict()["line"] == 3


def test_stop_payload():
    interp, inj, sink, res = run("STRING uno\nSTOP_PAYLOAD\nSTRING dos")
    assert res["result"] == "stopped"
    assert "".join(e["char"] for e in sink.of_type("keystroke")) == "uno"


def test_restart_payload_guard():
    code = "RESTART_PAYLOAD"
    with pytest.raises(DuckyRuntimeError) as e:
        run(code, options={"max_restarts": 2})
    assert e.value.to_dict()["code"] == "DUCKY-R005"


def test_loop_guard():
    code = "VAR $I = 0\nWHILE ( 1 == 1 )\n$I = ( $I + 1 )\nEND_WHILE"
    with pytest.raises(LoopGuardExceeded):
        run(code, options={"max_loop_iterations": 50})


def test_division_by_zero():
    with pytest.raises(DuckyRuntimeError) as e:
        run("VAR $X = ( 10 / 0 )")
    assert e.value.to_dict()["code"] == "DUCKY-R015"


def test_hold_release_events():
    interp, inj, sink, res = run("HOLD SHIFT\nSTRING x\nRELEASE SHIFT")
    assert inj.holds == ["SHIFT"] and inj.releases == ["SHIFT"]


def test_combo_event_and_injection():
    interp, inj, sink, res = run("CTRL ALT DELETE")
    assert inj.combos == [(("CTRL", "ALT"), "DELETE")]
    assert sink.of_type("combo")


def test_device_commands_noop_with_warning():
    interp, inj, sink, res = run("ATTACKMODE HID\nLED_G")
    ignored = sink.of_type("device_op_ignored")
    assert len(ignored) == 2
    assert len(inj.strokes) == 0


def test_random_number_range():
    interp, inj, sink, res = run("RANDOM_NUMBER")
    ch = sink.of_type("keystroke")[0]["char"]
    assert ch in "0123456789"


def test_random_int_internal():
    interp, inj, sink, res = run("VAR $X = $_RANDOM_INT")
    assert 0 <= interp.vars["$X"] <= 9


def test_random_range_custom():
    code = "$_RANDOM_MIN = 10\n$_RANDOM_MAX = 20\nVAR $X = $_RANDOM_INT"
    interp, inj, sink, res = run(code)
    assert 10 <= interp.vars["$X"] <= 20


def test_delay_timing_and_scale():
    interp, inj, sink, res = run("DELAY 50", options={"delay_scale": 0.1})
    delay_events = sink.of_type("delay")
    assert delay_events and delay_events[0]["ms"] == 50


def test_delay_below_minimum_warns():
    interp, inj, sink, res = run("DELAY 5")
    assert any("mínimo" in e["msg"] for e in sink.of_type("log"))


def test_statement_timing_in_timeline():
    interp, inj, sink, res = run("STRING ab\nDELAY 20")
    assert len(interp.timeline) == 2
    assert "elapsed_ms" in interp.timeline[0]


def test_readonly_internal_var_error():
    with pytest.raises(DuckyRuntimeError) as e:
        run("$_RANDOM_INT = 5")
    assert e.value.to_dict()["code"] == "DUCKY-R013"


def test_os_internal_var():
    interp, inj, sink, res = run("IF ( $_OS == LINUX ) THEN\nSTRING es_linux\nEND_IF",
                                 options={"os_name": "LINUX"})
    assert "".join(e["char"] for e in sink.of_type("keystroke")) == "es_linux"


def test_repeat_legacy():
    interp, inj, sink, res = run("STRINGLN hola\nREPEAT 2")
    chars = "".join(e["char"] for e in sink.of_type("keystroke"))
    assert chars == "hola\nhola\nhola\n"
