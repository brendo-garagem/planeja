"""Registra as fontes que vêm com o app (data/fonts) só para este processo.

Assim a Archivo funciona rodando da pasta, pelo install.sh ou dentro do Snap,
sem depender de estar instalada no sistema.
"""

from __future__ import annotations

import ctypes
import ctypes.util
from pathlib import Path

FONTS_DIR = Path(__file__).resolve().parents[2] / "data" / "fonts"


def register_bundled_fonts() -> None:
    lib = ctypes.util.find_library("fontconfig")
    if not lib or not FONTS_DIR.is_dir():
        return
    try:
        fc = ctypes.CDLL(lib)
        fc.FcConfigAppFontAddFile.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
        fc.FcConfigAppFontAddFile.restype = ctypes.c_int
        for font in sorted(FONTS_DIR.glob("*.ttf")):
            fc.FcConfigAppFontAddFile(None, str(font).encode())
    except (OSError, AttributeError):
        pass  # sem fontconfig: o GTK usa a fonte reserva definida no CSS
