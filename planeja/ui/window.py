from __future__ import annotations

from pathlib import Path
from typing import Callable

from gi.repository import Adw, Gio, GLib, Gtk

from planeja import APP_ID
from planeja.i18n import _
from planeja.db import Database
from planeja.ui.activities_view import ActivitiesView
from planeja.ui.week_view import WeekView

ICON_FILE = Path(__file__).resolve().parents[2] / "data" / "io.github.brendo_garagem.Planeja.svg"


class PlanejaWindow(Adw.ApplicationWindow):
    def __init__(self, app: Adw.Application, db: Database) -> None:
        super().__init__(application=app, title="Planejá")
        self.set_default_size(1320, 860)
        self.db = db
        self.theme = app.theme

        self.stack = Adw.ViewStack()
        if hasattr(self.stack, "set_enable_transitions"):  # libadwaita 1.7+: troca de aba com crossfade
            self.stack.set_enable_transitions(True)
        self.week_view = WeekView(self)
        self.activities_view = ActivitiesView(self)
        self.stack.add_titled(self.week_view, "week", _("Semana"))
        self.stack.add_titled(self.activities_view, "activities", _("Atividades"))

        brand = Gtk.Box(spacing=10, margin_start=10)
        # rodando da pasta: arquivo do projeto; no Snap/instalado: tema de ícones
        icon = Gtk.Image.new_from_file(str(ICON_FILE)) if ICON_FILE.exists() else Gtk.Image(icon_name=APP_ID)
        icon.set_pixel_size(22)
        brand.append(icon)
        brand.append(Gtk.Label(label="planejá", css_classes=["wordmark"]))

        menu = Gio.Menu()
        menu.append(_("Preferências"), "app.preferences")
        menu.append(_("Sair"), "app.quit")
        menu_btn = Gtk.MenuButton(icon_name="open-menu-symbolic", menu_model=menu,
                                  tooltip_text=_("Menu"), primary=True)

        header = Adw.HeaderBar()
        header.pack_start(brand)
        header.pack_end(menu_btn)
        header.set_title_widget(
            Adw.InlineViewSwitcher(stack=self.stack, display_mode=Adw.InlineViewSwitcherDisplayMode.LABELS)
        )

        toolbar = Adw.ToolbarView()
        toolbar.add_top_bar(header)
        toolbar.set_content(self.stack)

        self.toast_overlay = Adw.ToastOverlay(child=toolbar)
        self.set_content(self.toast_overlay)

        for name, callback in (
            ("prev-week", lambda *_: self.week_view.shift(-1)),
            ("next-week", lambda *_: self.week_view.shift(1)),
            ("today", lambda *_: self.week_view.go_today()),
        ):
            action = Gio.SimpleAction.new(name, None)
            action.connect("activate", callback)
            self.add_action(action)

        self.refresh()

    def refresh(self) -> None:
        self.theme.update_activities(self.db.activities(include_archived=True))
        self.week_view.refresh()
        self.activities_view.refresh()

    def on_account_changed(self) -> None:
        """Hoje só as Preferências mostram a conta; ponto de entrada para a sincronização."""
        dialog = self.get_visible_dialog()
        if dialog is not None and hasattr(dialog, "refresh_account"):
            dialog.refresh_account()

    def refresh_later(self) -> None:
        """Atualiza fora do handler atual (o widget que disparou será destruído)."""
        GLib.idle_add(lambda: self.refresh() and False)

    def toast(self, text: str, undo: Callable[[], None] | None = None) -> None:
        toast = Adw.Toast(title=text, timeout=4)
        if undo:
            toast.set_button_label(_("Desfazer"))
            toast.connect("button-clicked", lambda *_: (undo(), self.refresh()))
        self.toast_overlay.add_toast(toast)
