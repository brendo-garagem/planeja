"""Boas-vindas no primeiro uso: explica o app e oferece o login opcional."""

from __future__ import annotations

from gi.repository import Adw, Gtk

from planeja import APP_ID, config
from planeja.i18n import _


class WelcomeDialog(Adw.Dialog):
    def __init__(self, app, win) -> None:
        super().__init__(content_width=440, can_close=True)
        self.app = app
        self.win = win

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16,
                      margin_top=36, margin_bottom=28, margin_start=32, margin_end=32)
        icon = Gtk.Image(icon_name=APP_ID, pixel_size=64, halign=Gtk.Align.START)
        box.append(icon)
        box.append(Gtk.Label(label=_("Organize a sua semana"), xalign=0, wrap=True, css_classes=["welcome-title"]))
        box.append(Gtk.Label(
            label=_("Escreva o que você precisa fazer, no dia e no horário que quiser, e dê uma cor para cada coisa. "
                    "Depois de um mês planejando, o Planejá entende a sua rotina e sugere a semana pronta: "
                    "você só confirma."),
            xalign=0, wrap=True, css_classes=["muted"]))

        buttons = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, margin_top=12)
        if config.accounts_enabled():
            google = Gtk.Button(label=_("Continuar com o Google"), css_classes=["outline", "pill"])
            google.connect("clicked", lambda *_a: self._login("google"))
            buttons.append(google)
        start = Gtk.Button(label=_("Continuar sem conta") if config.accounts_enabled() else _("Começar"),
                           css_classes=["suggested-action", "pill"])
        start.connect("clicked", lambda *_a: self._finish())
        buttons.append(start)
        box.append(buttons)

        if config.accounts_enabled():
            box.append(Gtk.Label(
                label=_("A conta é opcional e você pode entrar depois, nas Preferências. "
                        "Por enquanto ela só identifica você; sincronizar entre aparelhos chega numa próxima versão."),
                xalign=0, wrap=True, css_classes=["caption", "muted"]))
        self.set_child(box)
        self.connect("closed", lambda *_a: self.app.db.set_setting("welcome", "1"))

    def _login(self, provider: str) -> None:
        self.app.login(provider)
        self._finish()

    def _finish(self) -> None:
        self.app.db.set_setting("welcome", "1")
        self.close()
