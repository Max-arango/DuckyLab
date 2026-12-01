"""Tests del debugger: breakpoints, step, pausa/reanudación, stop.

Semántica del debugger: un breakpoint pausa ANTES de ejecutar la
sentencia (estándar en cualquier depurador). Los tests parten la pausa
con dbg.pause() antes de arrancar el hilo cuando necesitan una pausa
determinista.
"""
import threading
import time

import pytest

from duckylab_engine import parse_program, Interpreter, EventCollector
from duckylab_engine.debugger import DebugController


def wait_until(pred, timeout=5.0):
    end = time.time() + timeout
    while time.time() < end:
        if pred():
            return True
        time.sleep(0.01)
    return False


def make_interp(code, sink=None, delay_scale=0.001):
    dbg = DebugController(sink=sink)
    interp = Interpreter(parse_program(code), sink=sink, debugger=dbg,
                         options={"delay_scale": delay_scale})
    return interp, dbg


def test_breakpoint_pauses_before_statement():
    sink = EventCollector()
    interp, dbg = make_interp(
        "VAR $I = 0\n$I = ( $I + 1 )\n$I = ( $I + 2 )", sink)
    dbg.set_breakpoints([2])
    done = []

    def worker():
        interp.run()
        done.append(True)

    t = threading.Thread(target=worker, daemon=True)
    t.start()
    assert wait_until(lambda: dbg.state() == DebugController.PAUSED)
    hit = sink.of_type("bp_hit")
    assert hit and hit[0]["line"] == 2
    # pausa ANTES de ejecutar la línea 2: la variable aún vale 0
    assert interp.vars["$I"] == 0
    dbg.resume()
    assert wait_until(lambda: bool(done))
    assert interp.vars["$I"] == 3
    assert dbg.state() == DebugController.RUN


def test_step_into_executes_one_statement_at_a_time():
    sink = EventCollector()
    interp, dbg = make_interp("STRING a\nSTRING b\nSTRING c", sink)
    dbg.pause()          # pausa determinista en la primera sentencia
    t = threading.Thread(target=interp.run, daemon=True)
    t.start()
    assert wait_until(lambda: dbg.state() == DebugController.PAUSED)
    lines = [sink.of_type("paused")[-1]["line"]]
    for _ in range(2):
        dbg.step("into")
        assert wait_until(lambda: dbg.state() == DebugController.PAUSED)
        lines.append(sink.of_type("paused")[-1]["line"])
    assert lines == [1, 2, 3]
    dbg.resume()
    t.join(timeout=5)


def test_step_over_skips_function_body():
    sink = EventCollector()
    interp, dbg = make_interp(
        "FUNCTION F()\nSTRING dentro\nEND_FUNCTION\nF()\nSTRING fuera", sink)
    dbg.pause()
    t = threading.Thread(target=interp.run, daemon=True)
    t.start()
    assert wait_until(lambda: dbg.state() == DebugController.PAUSED)
    assert sink.of_type("paused")[-1]["line"] == 1
    dbg.step("into")     # línea 4: llamada
    assert wait_until(lambda: dbg.state() == DebugController.PAUSED)
    assert sink.of_type("paused")[-1]["line"] == 4
    dbg.step("over")     # no entra en la función (línea 2)
    assert wait_until(lambda: dbg.state() == DebugController.PAUSED)
    assert sink.of_type("paused")[-1]["line"] == 5
    dbg.resume()
    t.join(timeout=5)


def test_step_out_returns_from_function():
    sink = EventCollector()
    interp, dbg = make_interp(
        "FUNCTION F()\nSTRING a\nSTRING b\nEND_FUNCTION\nF()\nSTRING z", sink)
    dbg.pause()
    t = threading.Thread(target=interp.run, daemon=True)
    t.start()
    assert wait_until(lambda: dbg.state() == DebugController.PAUSED)
    dbg.step("into")    # línea 4 (llamada)
    assert wait_until(lambda: dbg.state() == DebugController.PAUSED)
    dbg.step("into")    # entra en la función → línea 2
    assert wait_until(lambda: dbg.state() == DebugController.PAUSED)
    assert sink.of_type("paused")[-1]["line"] == 2
    dbg.step("out")     # sale de la función; la línea 5 ya se inició,
    # la siguiente sentencia ejecutable es la 6
    assert wait_until(lambda: dbg.state() == DebugController.PAUSED)
    assert sink.of_type("paused")[-1]["line"] == 6
    dbg.resume()
    t.join(timeout=5)


def test_stop_while_running_infinite_loop():
    sink = EventCollector()
    interp, dbg = make_interp(
        "VAR $I = 0\nWHILE ( 1 == 1 )\n$I = ( $I + 1 )\nEND_WHILE", sink)
    res = {}

    def worker():
        res["r"] = interp.run()

    t = threading.Thread(target=worker, daemon=True)
    t.start()
    time.sleep(0.05)
    dbg.stop()
    t.join(timeout=5)
    assert res["r"]["result"] == "stopped"


def test_stop_while_paused_at_breakpoint():
    sink = EventCollector()
    interp, dbg = make_interp("STRING a\nSTRING b\nSTRING c", sink)
    dbg.set_breakpoints([1])
    res = {}
    t = threading.Thread(target=lambda: res.update(r=interp.run()), daemon=True)
    t.start()
    assert wait_until(lambda: dbg.state() == DebugController.PAUSED)
    dbg.stop()
    t.join(timeout=5)
    assert res["r"]["result"] == "stopped"


def test_pause_mid_execution():
    sink = EventCollector()
    interp, dbg = make_interp(
        "STRING a\nDELAY 150\nSTRING b\nDELAY 150\nSTRING c",
        sink, delay_scale=1.0)
    t = threading.Thread(target=interp.run, daemon=True)
    t.start()
    time.sleep(0.05)          # el intérprete está dentro del primer DELAY
    dbg.pause()
    assert wait_until(lambda: dbg.state() == DebugController.PAUSED)
    dbg.resume()
    t.join(timeout=5)
    assert not t.is_alive()


def test_timeline_and_timing():
    sink = EventCollector()
    interp, dbg = make_interp("STRING ab\nDELAY 25", sink, delay_scale=1.0)
    interp.run()
    assert [x["stmt"] for x in interp.timeline] == ["TextStmt", "DelayStmt"]
    starts = sink.of_type("statement_start")
    ends = sink.of_type("statement_end")
    assert starts and ends and len(starts) == len(ends)
    assert all("elapsed_ms" in e for e in ends)
