from __future__ import annotations

import planeja.ui  # noqa: F401  (fixa versões do GTK/Adw)
from gi.repository import Adw, Gio

from planeja import APP_ID
from planeja.db import Database
from planeja.ui.fonts import register_bundled_fonts
from planeja.ui.style import Theme
from planeja.ui.window import PlanejaWindow


class PlanejaApp(Adw.Application):
    def __init__(self, db_path=None) -> None:
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.DEFAULT_FLAGS)
        self.db_path = db_path
        self.db: Database | None = None

    def do_startup(self) -> None:
        Adw.Application.do_startup(self)
        self.db = Database(self.db_path)
        register_bundled_fonts()
        self.theme = Theme()
        Adw.StyleManager.get_default().connect("notify::dark", lambda *_: self._on_dark_changed())

        quit_action = Gio.SimpleAction.new("quit", None)
        quit_action.connect("activate", lambda *_: self.quit())
        self.add_action(quit_action)
        self.set_accels_for_action("app.quit", ["<Control>q"])
        self.set_accels_for_action("win.prev-week", ["<Control>Left", "<Alt>Left"])
        self.set_accels_for_action("win.next-week", ["<Control>Right", "<Alt>Right"])
        self.set_accels_for_action("win.today", ["<Control>t"])

    def _on_dark_changed(self) -> None:
        self.theme.reload()
        win = self.props.active_window
        if win:
            win.refresh()  # o risco do pulado usa a cor do tema

    def do_activate(self) -> None:
        win = self.props.active_window or PlanejaWindow(self, self.db)
        win.present()

    def do_shutdown(self) -> None:
        if self.db:
            self.db.close()
        Adw.Application.do_shutdown(self)
