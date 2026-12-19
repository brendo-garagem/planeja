"""Toca os temas de som dos lembretes (data/sounds/*.ogg) com GStreamer."""

from __future__ import annotations

from pathlib import Path

SOUNDS_DIR = Path(__file__).resolve().parents[2] / "data" / "sounds"
from planeja.i18n import _

THEMES = [("sino", _("Sino")), ("marimba", _("Marimba")), ("suave", _("Suave")), ("nenhum", _("Sem som"))]

try:
    import gi

    gi.require_version("Gst", "1.0")
    from gi.repository import GLib, Gst

    Gst.init(None)
except (ImportError, ValueError):  # sem GStreamer: lembretes continuam, só sem som
    Gst = None

_playing = []  # mantém o player vivo até terminar


def play(theme: str) -> None:
    if Gst is None or theme == "nenhum":
        return
    path = SOUNDS_DIR / f"{theme}.ogg"
    if not path.exists():
        return
    player = Gst.ElementFactory.make("playbin", None)
    if player is None:
        return
    player.set_property("uri", path.as_uri())
    _playing.append(player)

    def stop():
        player.set_state(Gst.State.NULL)
        if player in _playing:
            _playing.remove(player)
        return False

    player.set_state(Gst.State.PLAYING)
    GLib.timeout_add_seconds(4, stop)
