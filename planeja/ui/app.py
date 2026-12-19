from __future__ import annotations

import datetime as dt
import threading
import time

import planeja.ui  # noqa: F401  (fixa versões do GTK/Adw)
from gi.repository import Adw, Gio, GLib, Gtk

from planeja import APP_ID, auth, config, session_store
from planeja.i18n import _
from planeja.db import Database
from planeja.reminders import due_reminders, reminder_key, reminder_text
from planeja.timeutil import fmt_hm
from planeja.ui import preferences, sound
from planeja.ui.fonts import register_bundled_fonts
from planeja.ui.style import Theme
from planeja.ui.window import PlanejaWindow

TICK_SECONDS = 20


class PlanejaApp(Adw.Application):
    def __init__(self, db_path=None, start_hidden: bool = False) -> None:
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.DEFAULT_FLAGS)
        self.db_path = db_path
        self.db: Database | None = None
        self.start_hidden = start_hidden
        self._held = False
        self._sent: set = set()
        self._first_activate = True
        self.session: auth.Session | None = None

    # ---------- ciclo de vida ----------

    def do_startup(self) -> None:
        Adw.Application.do_startup(self)
        self.db = Database(self.db_path)
        register_bundled_fonts()
        self.theme = Theme()
        Adw.StyleManager.get_default().connect("notify::dark", lambda *_: self._on_dark_changed())

        for name, callback, ptype in (
            ("quit", lambda *_: self.quit_for_real(), None),
            ("show", lambda *_: self.show_window(), None),
            ("preferences", lambda *_: self.open_preferences(), None),
            ("mark-done", self._on_mark_done, GLib.VariantType.new("x")),
        ):
            action = Gio.SimpleAction.new(name, ptype)
            action.connect("activate", callback)
            self.add_action(action)
        self.set_accels_for_action("app.quit", ["<Control>q"])
        self.set_accels_for_action("app.preferences", ["<Control>comma"])
        self.set_accels_for_action("win.prev-week", ["<Control>Left", "<Alt>Left"])
        self.set_accels_for_action("win.next-week", ["<Control>Right", "<Alt>Right"])
        self.set_accels_for_action("win.today", ["<Control>t"])

        self.session = session_store.load() if config.accounts_enabled() else None
        if self.session and self.session.expires_at - time.time() < 600:
            threading.Thread(target=self._refresh_session, daemon=True).start()

        # Blocos cujo aviso já passou quando o app abriu não disparam de novo.
        self._skip_past_reminders()
        GLib.timeout_add_seconds(TICK_SECONDS, self._tick)

    def do_activate(self) -> None:
        hidden = self.start_hidden and self._first_activate
        self._first_activate = False
        win = self.props.active_window or self._window()
        if hidden:
            self._hold_once()
        else:
            win.present()
            if self.db.setting("welcome", "0") != "1":
                from planeja.ui.welcome import WelcomeDialog

                WelcomeDialog(self, win).present(win)

    def do_shutdown(self) -> None:
        if self.db:
            self.db.close()
        Adw.Application.do_shutdown(self)

    def _window(self) -> PlanejaWindow:
        for w in self.get_windows():
            if isinstance(w, PlanejaWindow):
                return w
        win = PlanejaWindow(self, self.db)
        win.connect("close-request", self._on_close_request)
        return win

    def _on_dark_changed(self) -> None:
        self.theme.reload()
        for w in self.get_windows():
            if isinstance(w, PlanejaWindow):
                w.refresh()  # o risco do pulado usa a cor do tema

    # ---------- segundo plano ----------

    def _hold_once(self) -> None:
        if not self._held:
            self.hold()
            self._held = True

    def _on_close_request(self, win) -> bool:
        if preferences.get(self.db, "background") != "1":
            return False
        win.set_visible(False)
        if not self._held and self.db.setting("bg_hint", "0") != "1":
            self.db.set_setting("bg_hint", "1")
            n = Gio.Notification.new(_("O Planejá continua aberto"))
            n.set_body(_("Ele fica em segundo plano para avisar dos blocos. Para sair de vez, use Ctrl+Q."))
            n.set_default_action("app.show")
            self.send_notification("segundo-plano", n)
        self._hold_once()
        return True

    def show_window(self) -> None:
        self._window().present()

    def quit_for_real(self) -> None:
        if self._held:
            self.release()
            self._held = False
        self.quit()

    def open_preferences(self) -> None:
        win = self._window()
        win.present()
        preferences.PreferencesDialog(win).present(win)

    # ---------- conta ----------

    def _refresh_session(self) -> None:
        try:
            new = auth.refresh(self.session)
        except Exception:
            return  # sem internet ou sessão revogada: tenta de novo na próxima abertura
        session_store.save(new)
        GLib.idle_add(self._set_session, new)

    def _set_session(self, session) -> bool:
        self.session = session
        for w in self.get_windows():
            if isinstance(w, PlanejaWindow):
                w.on_account_changed()
        return False

    def login(self, provider: str) -> None:
        def open_url(url: str) -> None:
            GLib.idle_add(lambda: Gtk.UriLauncher.new(url).launch(self._window(), None, None) and False)

        def done(session, error):
            def apply():
                win = self._window()
                if session:
                    session_store.save(session)
                    self._set_session(session)
                    win.toast(_("Você entrou como {who}").format(who=session.name or session.email))
                else:
                    win.toast(error)
                return False
            GLib.idle_add(apply)

        auth.start_login(open_url, done)

    def logout(self) -> None:
        old = self.session
        session_store.clear()
        self._set_session(None)
        if old:
            threading.Thread(target=auth.logout, args=(old,), daemon=True).start()

    # ---------- lembretes ----------

    def _now(self) -> tuple[dt.date, int]:
        now = dt.datetime.now()
        return now.date(), now.hour * 60 + now.minute

    def _skip_past_reminders(self) -> None:
        today, now_min = self._now()
        lead = int(preferences.get(self.db, "lead"))
        for e in self.db.entries_between(today, today):
            if max(0, e.start_min - lead) < now_min - 2:
                self._sent.add(reminder_key(e))

    def _tick(self) -> bool:
        if preferences.get(self.db, "reminders") != "1":
            return True
        today, now_min = self._now()
        lead = int(preferences.get(self.db, "lead"))
        due = due_reminders(self.db.entries_between(today, today), today, now_min, lead, self._sent)
        if not due:
            return True
        names = {a.id: a.name for a in self.db.activities(include_archived=True)}
        for e in due:
            self._sent.add(reminder_key(e))
            n = Gio.Notification.new(f"{names.get(e.activity_id, _('Bloco'))} · {fmt_hm(e.start_min)}–{fmt_hm(e.end_min)}")
            n.set_body(reminder_text(lead, e.start_min, now_min))
            n.set_default_action("app.show")
            n.add_button_with_target(_("Marcar como feito"), "app.mark-done", GLib.Variant.new_int64(e.id))
            self.send_notification(f"bloco-{e.id}", n)
        sound.play(preferences.get(self.db, "sound"))
        return True

    def _on_mark_done(self, _action, param) -> None:
        entry_id = param.get_int64()
        self.db.set_entry_status(entry_id, "done")
        self.withdraw_notification(f"bloco-{entry_id}")
        for w in self.get_windows():
            if isinstance(w, PlanejaWindow):
                w.refresh()
