"""Perfiles de teclado y mapeo carácter → pulsación física.

Distingue explícitamente tres planos, como exige el encargo:
  1. carácter lógico   — lo que ``STRING`` quiere escribir (p. ej. ``ñ``, ``@``)
  2. tecla física      — tecla XKB (``AC10``), scancode HID USB usage y qcode QEMU
  3. distribución      — perfiles EN-US, ES-ES, ES-419 (Latinoamérica)

Fuente autoritativa de las distribuciones: xkeyboard-config (proyecto
freedesktop.org; ``symbols/us``, ``symbols/es``, ``symbols/latam``,
``symbols/latin`` [type4]), tal como se distribuye en el entorno de
desarrollo (``/usr/share/X11/xkb/symbols/``), consultado el 2026-12-01.
Niveles XKB por tecla: [base, Shift, AltGr, Shift+AltGr].
AltGr en PC se reporta como ``ALTGR`` (Right Alt); los consumidores lo
pueden traducir a Ctrl+Alt (p. ej. QMP).
"""
from __future__ import annotations

from dataclasses import dataclass, field

# ---------------------------------------------------------------- HID usages
# USB HID Usage Tables, página 0x07 (Keyboard/Keypad).
HID = {
    "NONE": 0x00, "A": 0x04, "B": 0x05, "C": 0x06, "D": 0x07, "E": 0x08, "F": 0x09,
    "G": 0x0A, "H": 0x0B, "I": 0x0C, "J": 0x0D, "K": 0x0E, "L": 0x0F, "M": 0x10,
    "N": 0x11, "O": 0x12, "P": 0x13, "Q": 0x14, "R": 0x15, "S": 0x16, "T": 0x17,
    "U": 0x18, "V": 0x19, "W": 0x1A, "X": 0x1B, "Y": 0x1C, "Z": 0x1D,
    "1": 0x1E, "2": 0x1F, "3": 0x20, "4": 0x21, "5": 0x22, "6": 0x23, "7": 0x24,
    "8": 0x25, "9": 0x26, "0": 0x27,
    "ENTER": 0x28, "ESC": 0x29, "BACKSPACE": 0x2A, "TAB": 0x2B, "SPACE": 0x2C,
    "MINUS": 0x2D, "EQUAL": 0x2E, "LBRACKET": 0x2F, "RBRACKET": 0x30,
    "BACKSLASH": 0x31, "SEMICOLON": 0x33, "APOSTROPHE": 0x34, "GRAVE": 0x35,
    "COMMA": 0x36, "DOT": 0x37, "SLASH": 0x38, "CAPSLOCK": 0x39,
    "F1": 0x3A, "F2": 0x3B, "F3": 0x3C, "F4": 0x3D, "F5": 0x3E, "F6": 0x3F,
    "F7": 0x40, "F8": 0x41, "F9": 0x42, "F10": 0x43, "F11": 0x44, "F12": 0x45,
    "PRINTSCREEN": 0x46, "SCROLLOCK": 0x47, "PAUSE": 0x48,
    "INSERT": 0x49, "HOME": 0x4A, "PAGEUP": 0x4B, "DELETE": 0x4C,
    "END": 0x4D, "PAGEDOWN": 0x4E, "RIGHT": 0x4F, "LEFT": 0x50,
    "DOWN": 0x51, "UP": 0x52, "NUMLOCK": 0x53,
    "KP_SLASH": 0x54, "KP_ASTERISK": 0x55, "KP_MINUS": 0x56, "KP_PLUS": 0x57,
    "KP_ENTER": 0x58, "KP_1": 0x59, "KP_2": 0x5A, "KP_3": 0x5B, "KP_4": 0x5C,
    "KP_5": 0x5D, "KP_6": 0x5E, "KP_7": 0x5F, "KP_8": 0x60, "KP_9": 0x61,
    "KP_0": 0x62, "KP_DOT": 0x63, "ISO_LESS": 0x64,  # tecla ISO < > \
    "MENU": 0x65,
    "LCTRL": 0xE0, "LSHIFT": 0xE1, "LALT": 0xE2, "LGUI": 0xE3,
    "RCTRL": 0xE4, "RSHIFT": 0xE5, "RALT": 0xE6, "RGUI": 0xE7,
}

# Bits del informe USB HID (byte de modificadores)
MOD_FLAGS = {"CTRL": 0x01, "SHIFT": 0x02, "ALT": 0x04, "GUI": 0x08,
             "ALTGR": 0x40}  # RALT; consumidores pueden traducir a Ctrl+Alt


@dataclass(frozen=True)
class Stroke:
    """Una pulsación física: tecla XKB + scancode HID + qcode QEMU + modificadores."""
    hid: int
    mods: tuple = ()            # ("SHIFT",) / ("ALTGR",) / () …
    xkb_key: str = ""           # tecla física XKB, p. ej. "AC10"
    qcode: str = ""             # qcode QEMU equivalente, p. ej. "semicolon"

    def to_dict(self) -> dict:
        return {"hid": self.hid, "mods": list(self.mods),
                "xkb_key": self.xkb_key, "qcode": self.qcode}


@dataclass(frozen=True)
class MappedChar:
    """Resultado de mapear un carácter en una distribución: secuencia de pulsaciones."""
    char: str
    layout: str
    strokes: tuple = field(default_factory=tuple)   # 1..n Stroke (teclas muertas incluidas)

    def to_dict(self) -> dict:
        return {"char": self.char, "layout": self.layout,
                "strokes": [s.to_dict() for s in self.strokes]}


def _k(name: str, mods=(), qcode: str | None = None) -> Stroke:
    """Stroke a partir de un nombre de tecla HID estándar."""
    return Stroke(hid=HID[name], mods=tuple(mods), xkb_key=name,
                  qcode=qcode if qcode is not None else name.lower())


def _mods(spec: str) -> tuple:
    """Convierte "ALTGR_SHIFT" → ("ALTGR", "SHIFT"); "SHIFT" → ("SHIFT",); "" → ()."""
    if not spec:
        return ()
    parts = spec.split("_")
    if "SHIFT" in parts and "ALTGR" in parts:
        return ("ALTGR", "SHIFT")
    return tuple(parts)


# Pulsaciones canónicas para teclas nombradas y modificadores (qcode QEMU
# incluido; cadena vacía = la consola no soporta esa tecla).
DUCKY_KEY_STROKES = {
    "ENTER": _k("ENTER", (), "ret"),
    "ESC": _k("ESC", (), "esc"),
    "BACKSPACE": _k("BACKSPACE", (), "backspace"),
    "DELETE": _k("DELETE", (), "delete"),
    "UP": _k("UP", (), "up"), "DOWN": _k("DOWN", (), "down"),
    "LEFT": _k("LEFT", (), "left"), "RIGHT": _k("RIGHT", (), "right"),
    "PAGEUP": _k("PAGEUP", (), "pgup"), "PAGEDOWN": _k("PAGEDOWN", (), "pgdn"),
    "HOME": _k("HOME", (), "home"), "END": _k("END", (), "end"),
    "INSERT": _k("INSERT", (), "insert"),
    "PRINTSCREEN": _k("PRINTSCREEN", (), "sysrq"),
    "MENU": _k("MENU", (), ""),
    "PAUSE": _k("PAUSE", (), "pause"), "BREAK": _k("PAUSE", (), "pause"),
    "TAB": _k("TAB", (), "tab"), "SPACE": _k("SPACE", (), "spc"),
    "CAPSLOCK": _k("CAPSLOCK", (), "caps_lock"),
    "NUMLOCK": _k("NUMLOCK", (), "num_lock"),
    "SCROLLOCK": _k("SCROLLOCK", (), "scroll_lock"),
}
DUCKY_KEY_STROKES.update(
    {f"F{i}": _k(f"F{i}", (), f"f{i}") for i in range(1, 13)})
DUCKY_KEY_STROKES.update(
    {L: _k(L, (), L.lower()) for L in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"})
DUCKY_KEY_STROKES.update({d: _k(d, (), d) for d in "0123456789"})

MODIFIER_STROKES = {
    "CTRL": _k("LCTRL", (), "ctrl"),
    "SHIFT": _k("LSHIFT", (), "shift"),
    "ALT": _k("LALT", (), "alt"),
    "GUI": _k("LGUI", (), "meta_l"),
    "ALTGR": _k("RALT", (), "alt_r"),
}


# Teclas muertas por distribución (carácter muerto → Stroke físico).
DEAD_KEY_STROKE = {
    "es-es": {
        "´": _k("APOSTROPHE", (), "apostrophe"),          # <AC11> dead_acute
        "`": _k("LBRACKET", (), "bracket_left"),          # <AD11> dead_grave
        "¨": _k("APOSTROPHE", ("SHIFT",), "apostrophe"),  # <AC11> Shift dead_diaeresis
        "^": _k("LBRACKET", ("SHIFT",), "bracket_left"),  # <AD11> Shift dead_circumflex
        "~": _k("SEMICOLON", ("ALTGR",), "semicolon"),    # <AC10> AltGr dead_tilde
    },
    "es-419": {
        "´": _k("LBRACKET", (), "bracket_left"),          # <AD11> dead_acute
        "¨": _k("LBRACKET", ("SHIFT",), "bracket_left"),  # <AD11> Shift dead_diaeresis
        "`": _k("BACKSLASH", ("ALTGR",), "backslash"),    # <BKSL> AltGr dead_grave
        "^": _k("APOSTROPHE", ("ALTGR",), "apostrophe"),  # <AC11> AltGr dead_circumflex
    },
}

# Composición de teclas muertas (vocales estándar + n/ñ/c)
DEAD_COMPOSITION = {
    "´": {"a": "á", "e": "é", "i": "í", "o": "ó", "u": "ú", "y": "ý", "c": "ć",
          "A": "Á", "E": "É", "I": "Í", "O": "Ó", "U": "Ú", "Y": "Ý", "C": "Ć"},
    "`": {"a": "à", "e": "è", "i": "ì", "o": "ò", "u": "ù", "A": "À", "E": "È",
          "I": "Ì", "O": "Ò", "U": "Ù"},
    "¨": {"u": "ü", "a": "ä", "e": "ë", "i": "ï", "o": "ö", "U": "Ü", "A": "Ä",
          "E": "Ë", "I": "Ï", "O": "Ö"},
    "^": {"a": "â", "e": "ê", "i": "î", "o": "ô", "u": "û", "A": "Â", "E": "Ê",
          "I": "Î", "O": "Ô", "U": "Û"},
    "~": {"a": "ã", "o": "õ", "n": "ñ", "A": "Ã", "O": "Õ", "N": "Ñ"},
}


# ---------------------------------------------------------------------------
# Tablas por distribución. Solo se mapea lo que la distribución produce de
# verdad; los caracteres ausentes se reportan UNMAPPED (p. ej. el apóstrofo
# ASCII "'" no existe en ES-ES: su tecla produce dead_acute).
# ---------------------------------------------------------------------------
LAYOUTS: dict[str, dict[str, tuple]] = {}


def _letters(table: dict) -> None:
    for low, up in zip("abcdefghijklmnopqrstuvwxyz", "ABCDEFGHIJKLMNOPQRSTUVWXYZ"):
        table[low] = (_k(low.upper()),)
        table[up] = (_k(low.upper(), ("SHIFT",)),)


def _digits(table: dict) -> None:
    for d in "1234567890":
        table[d] = (_k(d),)


def _pairs(table: dict, mapping: dict) -> None:
    """mapping: carácter → lista de (tecla_HID, modificador_spec)."""
    for ch, entries in mapping.items():
        strokes = []
        for keyname, spec in entries:
            strokes.append(_k(keyname, _mods(spec)))
        table[ch] = tuple(strokes)


# ---- EN-US (symbols/us, ANSI básico) ---------------------------------------
_us: dict = {}
_letters(_us)
_digits(_us)
_pairs(_us, {
    "!": [("1", "SHIFT")], "@": [("2", "SHIFT")], "#": [("3", "SHIFT")],
    "$": [("4", "SHIFT")], "%": [("5", "SHIFT")], "^": [("6", "SHIFT")],
    "&": [("7", "SHIFT")], "*": [("8", "SHIFT")], "(": [("9", "SHIFT")],
    ")": [("0", "SHIFT")],
    "-": [("MINUS", "")], "_": [("MINUS", "SHIFT")],
    "=": [("EQUAL", "")], "+": [("EQUAL", "SHIFT")],
    "[": [("LBRACKET", "")], "{": [("LBRACKET", "SHIFT")],
    "]": [("RBRACKET", "")], "}": [("RBRACKET", "SHIFT")],
    "\\": [("BACKSLASH", "")], "|": [("BACKSLASH", "SHIFT")],
    ";": [("SEMICOLON", "")], ":": [("SEMICOLON", "SHIFT")],
    "'": [("APOSTROPHE", "")], '"': [("APOSTROPHE", "SHIFT")],
    ",": [("COMMA", "")], "<": [("COMMA", "SHIFT")],
    ".": [("DOT", "")], ">": [("DOT", "SHIFT")],
    "/": [("SLASH", "")], "?": [("SLASH", "SHIFT")],
    "`": [("GRAVE", "")], "~": [("GRAVE", "SHIFT")],
    " ": [("SPACE", "")], "\n": [("ENTER", "")], "\t": [("TAB", "")],
})
LAYOUTS["en-us"] = _us

# ---- ES-ES (symbols/es + latin(type4)) -------------------------------------
_es: dict = {}
_letters(_es)
_digits(_es)
_pairs(_es, {
    "º": [("GRAVE", "")],           # <TLDE> masculine
    "ª": [("GRAVE", "SHIFT")],      # <TLDE> ordfeminine
    "!": [("1", "SHIFT")],
    "|": [("1", "ALTGR")],          # <AE01> AltGr bar
    "¡": [("1", "ALTGR_SHIFT")],    # <AE01> Shift+AltGr exclamdown
    '"': [("2", "SHIFT")],          # <AE02> quotedbl
    "@": [("2", "ALTGR")],          # <AE02> AltGr at
    "·": [("3", "SHIFT")],          # <AE03> periodcentered
    "#": [("3", "ALTGR")],          # <AE03> AltGr numbersign
    "£": [("3", "ALTGR_SHIFT")],
    "$": [("4", "SHIFT")],
    "~": [("4", "ALTGR")],          # <AE04> AltGr asciitilde
    "%": [("5", "SHIFT")],
    "&": [("6", "SHIFT")],
    "¬": [("6", "ALTGR")],
    "/": [("7", "SHIFT")],
    "{": [("7", "ALTGR")],
    "(": [("8", "SHIFT")],
    "[": [("8", "ALTGR")],
    ")": [("9", "SHIFT")],
    "]": [("9", "ALTGR")],
    "=": [("0", "SHIFT")],
    "}": [("0", "ALTGR")],
    "?": [("APOSTROPHE", "SHIFT")],  # <AE11> question
    "¿": [("APOSTROPHE", "ALTGR_SHIFT")],  # <AE11> Shift+AltGr questiondown
    "+": [("EQUAL", "")],            # <AD12> plus
    "*": [("EQUAL", "SHIFT")],
    "ñ": [("SEMICOLON", "")],        # <AC10> ntilde
    "Ñ": [("SEMICOLON", "SHIFT")],
    "ç": [("BACKSLASH", "")],        # <BKSL> ccedilla
    "Ç": [("BACKSLASH", "SHIFT")],
    ",": [("COMMA", "")],
    ";": [("COMMA", "SHIFT")],
    ".": [("DOT", "")],
    ":": [("DOT", "SHIFT")],
    "-": [("MINUS", "")],
    "_": [("MINUS", "SHIFT")],
    "<": [("ISO_LESS", "")],         # tecla ISO <LSGT>
    ">": [("ISO_LESS", "SHIFT")],
    "\\": [("GRAVE", "ALTGR")],      # <TLDE> AltGr backslash
    " ": [("SPACE", "")], "\n": [("ENTER", "")], "\t": [("TAB", "")],
})
LAYOUTS["es-es"] = _es

# ---- ES-419 / Latinoamérica (symbols/latam + latin(type4)) -----------------
_lat: dict = {}
_letters(_lat)
_digits(_lat)
_pairs(_lat, {
    "|": [("GRAVE", "")],            # <TLDE> bar
    "°": [("GRAVE", "SHIFT")],       # <TLDE> degree
    "!": [("1", "SHIFT")],
    "¡": [("1", "ALTGR_SHIFT")],     # <AE01> Shift+AltGr exclamdown
    '"': [("2", "SHIFT")],
    "@": [("2", "ALTGR")],           # <AE02> AltGr at
    "#": [("3", "SHIFT")],           # <AE03> numbersign (¡LatAm: # es Shift+3!)
    "·": [("3", "ALTGR")],           # <AE03> AltGr periodcentered
    "$": [("4", "SHIFT")],
    "%": [("5", "SHIFT")],
    "&": [("6", "SHIFT")],
    "¬": [("6", "ALTGR")],
    "/": [("7", "SHIFT")],
    "{": [("7", "ALTGR")],
    "(": [("8", "SHIFT")],
    "[": [("8", "ALTGR")],
    ")": [("9", "SHIFT")],
    "]": [("9", "ALTGR")],
    "=": [("0", "SHIFT")],
    "}": [("0", "ALTGR")],
    "?": [("APOSTROPHE", "SHIFT")],
    "¿": [("APOSTROPHE", "ALTGR_SHIFT")],
    "+": [("EQUAL", "")],
    "*": [("EQUAL", "SHIFT")],
    "ñ": [("SEMICOLON", "")],
    "Ñ": [("SEMICOLON", "SHIFT")],
    "~": [("SEMICOLON", "ALTGR")],   # <AC10> AltGr asciitilde (¡difiere de ES-ES!)
    ",": [("COMMA", "")],
    ";": [("COMMA", "SHIFT")],
    ".": [("DOT", "")],
    ":": [("DOT", "SHIFT")],
    "-": [("MINUS", "")],
    "_": [("MINUS", "SHIFT")],
    "<": [("ISO_LESS", "")],
    ">": [("ISO_LESS", "SHIFT")],
    "\\": [("ISO_LESS", "ALTGR")],
    " ": [("SPACE", "")], "\n": [("ENTER", "")], "\t": [("TAB", "")],
})
LAYOUTS["es-419"] = _lat

LAYOUT_LABELS = {
    "en-us": "Inglés EE. UU. (QWERTY ANSI)",
    "es-es": "Español España (ISO)",
    "es-419": "Español Latinoamérica (ISO)",
}


# ---------------------------------------------------------------------------
# API principal
# ---------------------------------------------------------------------------
def map_char(char: str, layout: str) -> MappedChar | None:
    """Mapea un carácter a pulsaciones físicas en una distribución.

    Devuelve ``None`` si la distribución no produce ese carácter (UNMAPPED).
    Los caracteres compuestos por teclas muertas (á, é, ü…) devuelven una
    secuencia ``[tecla_muerta, letra]`` — el huésped compone el glifo, igual
    que con un teclado físico.
    """
    table = LAYOUTS.get(layout)
    if table is None:
        raise ValueError(f"distribución desconocida: {layout}")

    if char in table:
        return _mc(char, layout, list(table[char]))

    # Carácter que en esta distribución ES una tecla muerta (p. ej. "´" en
    # ES-ES): un teclado físico lo produce con la tecla muerta + espacio.
    if char in DEAD_KEY_STROKE.get(layout, {}):
        space = table.get(" ")
        if space:
            return _mc(char, layout, [DEAD_KEY_STROKE[layout][char], *space])

    # Composición con teclas muertas: 'á' = dead_acute + 'a'. Buscar en el
    # índice inverso de DEAD_COMPOSITION (compuesto → letra base).
    if len(char) == 1:
        for dead, compose in DEAD_COMPOSITION.items():
            base = next((b for b, v in compose.items() if v == char), None)
            if base is not None and dead in DEAD_KEY_STROKE.get(layout, {}):
                if base in table:  # la letra base existe en esta distribución
                    return _mc(char, layout, [DEAD_KEY_STROKE[layout][dead],
                                              *table[base]])
    return None


def _mc(char: str, layout: str, strokes: list[Stroke]) -> MappedChar:
    return MappedChar(char=char, layout=layout, strokes=tuple(strokes))


def map_text(text: str, layout: str) -> list[MappedChar | None]:
    return [map_char(c, layout) for c in text]


def known_layouts() -> list[str]:
    return sorted(LAYOUTS.keys())
