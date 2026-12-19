"""Preferências: lembretes, som e segundo plano."""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

from gi.repository import Adw, Gtk

from planeja import APP_ID, config
from planeja.i18n import _
from planeja.reminders import LEADS
from planeja.ui import sound

DEFAULTS = {"reminders": "1", "lead": "10", "sound": "sino", "background": "1", "autostart": "0"}


def get(db, key: str) -> str:
    return db.setting(key, DEFAULTS[key])


def autostart_file() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return Path(base) / "autostart" / f"{APP_ID}.desktop"


def set_autostart(enabled: bool) -> None:
    path = autostart_file()
    if not enabled:
        path.unlink(missing_ok=True)
        return
    if os.environ.get("SNAP"):
        command = "planeja"
    else:
        command = shutil.which("planeja") or f"{sys.executable} -m planeja"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "[Desktop Entry]\nType=Application\nName=Planejá\n"
        f"Exec={command} --background\nIcon={APP_ID}\n"
        "X-GNOME-Autostart-enabled=true\nNoDisplay=true\n"
    )


def _lead_label(m: int) -> str:
    return _("Na hora") if m == 0 else _("{n} minutos antes").format(n=m)


class PreferencesDialog(Adw.PreferencesDialog):
    def __init__(self, win) -> None:
        super().__init__(title=_("Preferências"))
        self.db = win.db
        self.app = win.get_application()
        self.account_group = None
        page = Adw.PreferencesPage(title=_("Lembretes"), icon_name="preferences-system-notifications-symbolic")
        self.add(page)

        reminders = Adw.PreferencesGroup(
            title=_("Lembretes"),
            description=_("Um aviso com som antes de cada bloco planejado. Dá para marcar como feito direto pelo aviso."),
        )
        page.add(reminders)

        self.on_row = Adw.SwitchRow(title=_("Avisar antes de cada bloco"), active=get(self.db, "reminders") == "1")
        self.on_row.connect("notify::active", lambda r, _p: self.db.set_setting("reminders", "1" if r.get_active() else "0"))
        reminders.add(self.on_row)

        self.lead_row = Adw.ComboRow(title=_("Quando avisar"), model=Gtk.StringList.new([_lead_label(m) for m in LEADS]))
        current = int(get(self.db, "lead"))
        self.lead_row.set_selected(LEADS.index(current) if current in LEADS else 2)
        self.lead_row.connect("notify::selected", lambda r, _p: self.db.set_setting("lead", str(LEADS[r.get_selected()])))
        reminders.add(self.lead_row)

        keys = [k for k, _ in sound.THEMES]
        self.sound_row = Adw.ComboRow(title=_("Som"), model=Gtk.StringList.new([label for _, label in sound.THEMES]))
        theme = get(self.db, "sound")
        self.sound_row.set_selected(keys.index(theme) if theme in keys else 0)
        self.sound_row.connect("notify::selected", self._on_sound)
        listen = Gtk.Button(icon_name="media-playback-start-symbolic", tooltip_text=_("Ouvir"),
                            valign=Gtk.Align.CENTER, css_classes=["flat"])
        listen.connect("clicked", lambda *_: sound.play(keys[self.sound_row.get_selected()]))
        self.sound_row.add_suffix(listen)
        reminders.add(self.sound_row)

        for row in (self.lead_row, self.sound_row):
            self.on_row.bind_property("active", row, "sensitive", 2)  # SYNC_CREATE

        bg = Adw.PreferencesGroup(
            title=_("Segundo plano"),
            description=_("Os lembretes só chegam enquanto o Planejá está aberto ou rodando em segundo plano."),
        )
        page.add(bg)
        bg_row = Adw.SwitchRow(
            title=_("Continuar rodando ao fechar a janela"),
            subtitle=_("Para sair de vez, use Sair no menu ou Ctrl+Q"),
            active=get(self.db, "background") == "1",
        )
        bg_row.connect("notify::active", lambda r, _p: self.db.set_setting("background", "1" if r.get_active() else "0"))
        bg.add(bg_row)

        auto_row = Adw.SwitchRow(
            title=_("Abrir ao entrar no computador"),
            subtitle=_("Começa escondido, só para avisar dos blocos"),
            active=get(self.db, "autostart") == "1",
        )
        auto_row.connect("notify::active", self._on_autostart)
        bg.add(auto_row)

        if config.accounts_enabled():
            account_page = Adw.PreferencesPage(title=_("Conta"), icon_name="avatar-default-symbolic")
            self.add(account_page)
            self.account_page = account_page
            self.refresh_account()

    def refresh_account(self) -> None:
        if not config.accounts_enabled():
            return
        if self.account_group is not None:
            self.account_page.remove(self.account_group)
        session = self.app.session
        group = Adw.PreferencesGroup(
            title=_("Conta"),
            description=_("Opcional. Por enquanto a conta só identifica você; "
                          "sincronizar entre aparelhos chega numa próxima versão."),
        )
        if session:
            row = Adw.ActionRow(title=session.name or session.email,
                                subtitle=_("Conectado com o Google") if session.provider == "google" else session.email,
                                use_markup=False)
            out = Gtk.Button(label=_("Sair da conta"), valign=Gtk.Align.CENTER, css_classes=["outline"])
            out.connect("clicked", lambda *_a: self._logout())
            row.add_suffix(out)
            group.add(row)
        else:
            row = Adw.ActionRow(title=_("Você está usando o Planejá sem conta"), use_markup=False)
            btn = Gtk.Button(label=_("Entrar com o Google"), valign=Gtk.Align.CENTER, css_classes=["outline"])
            btn.connect("clicked", lambda *_a: self.app.login("google"))
            row.add_suffix(btn)
            group.add(row)
        self.account_page.add(group)
        self.account_group = group

    def _logout(self) -> None:
        self.app.logout()
        self.refresh_account()

    def _on_sound(self, row, _pspec) -> None:
        key = sound.THEMES[row.get_selected()][0]
        self.db.set_setting("sound", key)
        sound.play(key)

    def _on_autostart(self, row, _pspec) -> None:
        enabled = row.get_active()
        self.db.set_setting("autostart", "1" if enabled else "0")
        set_autostart(enabled)
