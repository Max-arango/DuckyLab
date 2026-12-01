"""Compatibilidad entre DuckyScript 1.0 (legado) y 3.0, y validador."""
import pytest

from duckylab_engine import parse_program, Interpreter, EventCollector, validate_source
from duckylab_engine.command_registry import COMMANDS, PENDING, DEVICE_ONLY


class NullInjector:
    def keystroke(self, s, line): pass
    def combo(self, m, k, line): pass
    def hold(self, k, line): pass
    def release(self, k, line): pass
    def reset(self): pass


def _collect(code, layout="en-us", options=None):
    sink = EventCollector()
    interp = Interpreter(parse_program(code), layout=layout, sink=sink,
                         injector=NullInjector(), options=options)
    res = interp.run()
    return sink, interp, res


def test_ds1_payload_runs_unmodified():
    # payload estilo DuckyScript 1.0 (REM, DELAY, STRING, GUI, ENTER, REPEAT)
    code = ("REM payload clasico\n"
            "DELAY 1000\n"
            "GUI r\n"
            "DELAY 500\n"
            "STRING notepad\n"
            "ENTER\n"
            "DELAY 500\n"
            "STRING Hola desde el payload clasico\n"
            "REPEAT 2\n")
    sink, interp, res = _collect(code, options={"delay_scale": 0.001})
    assert res["result"] == "completed"
    chars = "".join(e["char"] for e in sink.of_type("keystroke"))
    assert "notepad" in chars


def test_ds3_control_flow_superset():
    code = ("VAR $N = 0\n"
            "WHILE ( $N < 2 )\n"
            "IF ( $N == 0 ) THEN\nSTRINGLN cero\nELSE\nSTRINGLN uno\nEND_IF\n"
            "$N = ( $N + 1 )\nEND_WHILE\n")
    sink, interp, res = _collect(code)
    chars = "".join(e["char"] for e in sink.of_type("keystroke"))
    assert chars == "cero\nuno\n"


def test_validator_reports_delay_warning():
    issues = validate_source("DELAY 5")
    assert any(i["level"] == "warning" and i["code"] == "DUCKY-W003"
               for i in issues)


def test_validator_reports_device_command():
    issues = validate_source("ATTACKMODE HID")
    assert any(i["level"] == "warning" and i["code"] == "DUCKY-W004"
               for i in issues)


def test_validator_reports_unknown_command():
    issues = validate_source("STRINGLN x\nESTO NO EXISTE")
    errs = [i for i in issues if i["level"] == "error"]
    assert errs and errs[0]["line"] == 2


def test_validator_reports_unassigned_variable():
    issues = validate_source("IF ( $FALTA == 1 ) THEN\nSTRING x\nEND_IF")
    assert any(i["code"] == "DUCKY-W006" for i in issues)


def test_validator_clean_payload_no_errors():
    issues = validate_source("STRINGLN hola\nDELAY 500\nGUI r")
    assert not any(i["level"] == "error" for i in issues)


def test_command_matrix_no_pending_invented_commands():
    # los comandos PENDING deben documentarse, no implementarse
    by_name = {c["name"]: c for c in COMMANDS}
    assert by_name["STRING_DELAY"]["status"] == PENDING
    assert by_name["ATTACKMODE"]["status"] == DEVICE_ONLY
    # todo comando implementado tiene ejemplo y descripción
    for c in COMMANDS:
        assert c["description"] and c["syntax"]
        assert c["status"] in ("implemented", "simulated", "device_only",
                               "pending")
