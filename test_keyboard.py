"""Tests de perfiles de teclado: carácter lógico vs tecla física vs distribución."""
import pytest

from duckylab_engine.keyboard import (map_char, map_text, LAYOUTS,
                                      known_layouts, DUCKY_KEY_STROKES,
                                      MODIFIER_STROKES)


def test_layouts_registered():
    assert set(known_layouts()) == {"en-us", "es-es", "es-419"}
    assert set(LAYOUTS) == {"en-us", "es-es", "es-419"}


def test_enus_letters_and_digits():
    a = map_char("a", "en-us")
    assert a.strokes[0].xkb_key == "A" and a.strokes[0].mods == ()
    A_ = map_char("A", "en-us")
    assert A_.strokes[0].mods == ("SHIFT",)
    assert map_char("5", "en-us").strokes[0].xkb_key == "5"


def test_enus_punctuation():
    assert map_char("!", "en-us").strokes[0].xkb_key == "1"
    assert map_char("@", "en-us").strokes[0].mods == ("SHIFT",)
    assert map_char("?", "en-us").strokes[0].xkb_key == "SLASH"


def test_spanish_n_tilde_position():
    m = map_char("ñ", "es-es")
    assert m.strokes[0].xkb_key == "SEMICOLON"
    m2 = map_char("ñ", "es-419")
    assert m2.strokes[0].xkb_key == "SEMICOLON"


def test_n_tilde_missing_in_enus():
    assert map_char("ñ", "en-us") is None


def test_at_sign_differs_between_layouts():
    # EN-US: Shift+2 ; ES-ES: AltGr+2 ; ES-419: AltGr+2
    us = map_char("@", "en-us")
    es = map_char("@", "es-es")
    lat = map_char("@", "es-419")
    assert us.strokes[0].mods == ("SHIFT",)
    assert es.strokes[0].mods == ("ALTGR",)
    assert lat.strokes[0].mods == ("ALTGR",)


def test_hash_differs_es_vs_latam():
    # ES-ES: AltGr+3 produce # ; ES-419: # es Shift+3 (¡diferencia real!)
    es = map_char("#", "es-es")
    lat = map_char("#", "es-419")
    assert es.strokes[0].mods == ("ALTGR",)
    assert lat.strokes[0].mods == ("SHIFT",)


def test_tilde_differs_es_vs_latam():
    es = map_char("~", "es-es")
    lat = map_char("~", "es-419")
    assert es.strokes[0].xkb_key == "4"      # AltGr+4 en España
    assert lat.strokes[0].xkb_key == "SEMICOLON"  # AltGr+ñ en LatAm


def test_dead_keys_compose_acutes():
    m = map_char("á", "es-es")
    assert len(m.strokes) == 2
    assert m.strokes[0].xkb_key == "APOSTROPHE"   # dead_acute (AC11)
    assert m.strokes[1].xkb_key == "A"
    u = map_char("ü", "es-es")
    assert u.strokes[0].mods == ("SHIFT",)        # dead_diaeresis = Shift+AC11


def test_dead_key_alone_uses_space():
    m = map_char("´", "es-es")
    assert [s.xkb_key for s in m.strokes] == ["APOSTROPHE", "SPACE"]


def test_apostrophe_absent_in_es():
    # el apóstrofo ASCII no existe en ES-ES (su tecla produce dead_acute)
    assert map_char("'", "es-es") is None


def test_brackets_altgr_es():
    assert map_char("[", "es-es").strokes[0].mods == ("ALTGR",)
    assert map_char("]", "es-es").strokes[0].mods == ("ALTGR",)


def test_backslash_positions():
    us = map_char("\\", "en-us")
    assert us.strokes[0].xkb_key == "BACKSLASH"
    es = map_char("\\", "es-es")
    assert es.strokes[0].mods == ("ALTGR",)   # AltGr+º en ES


def test_map_text_sequence():
    mapped = map_text("a@", "en-us")
    assert [m.char for m in mapped] == ["a", "@"]
    assert mapped[1].strokes[0].mods == ("SHIFT",)


def test_unknown_layout_raises():
    with pytest.raises(ValueError):
        map_char("a", "xx-XX")


def test_enter_space_tab():
    for ch, key in [("\n", "ENTER"), (" ", "SPACE"), ("\t", "TAB")]:
        assert map_char(ch, "es-419").strokes[0].xkb_key == key


def test_special_keys_registry():
    assert DUCKY_KEY_STROKES["ENTER"].qcode == "ret"
    assert DUCKY_KEY_STROKES["PRINTSCREEN"].qcode == "sysrq"
    assert DUCKY_KEY_STROKES["F12"].hid == 0x45
    assert "GUI" in MODIFIER_STROKES
    assert MODIFIER_STROKES["GUI"].hid == 0xE3
