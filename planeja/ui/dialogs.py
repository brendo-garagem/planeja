from __future__ import annotations

import datetime as dt
from collections import defaultdict

from gi.repository import Adw, Gtk

from planeja.db import Activity, Entry
from planeja.timeutil import WEEKDAYS_LONG, fmt_duration, fmt_hm, parse_hm
from planeja.ui.style import hex_to_rgba, rgba_to_hex

DAY_MINUTES = 24 * 60
STATUSES = [("planned", "Planejado"), ("done", "Feito"), ("skipped", "Pulado")]


def _dialog_shell(dialog: Adw.Dialog, content: Gtk.Widget, save_label: str = "Salvar"):
    """Cabeçalho Cancelar/Salvar + conteúdo. Devolve o botão de salvar."""
    header = Adw.HeaderBar(show_start_title_buttons=False, show_end_title_buttons=False)
    cancel = Gtk.Button(label="Cancelar")
    cancel.connect("clicked", lambda *_: dialog.close())
    save = Gtk.Button(label=save_label, css_classes=["suggested-action"])
    header.pack_start(cancel)
    header.pack_end(save)
    toolbar = Adw.ToolbarView()
    toolbar.add_top_bar(header)
    toolbar.set_content(content)
    dialog.set_child(toolbar)
    return save, toolbar


class EntryDialog(Adw.Dialog):
    """Criar ou editar um bloco da semana."""

    def __init__(self, win, week_view, day: dt.date, entry: Entry | None = None) -> None:
        super().__init__(title="Editar bloco" if entry else "Novo bloco", content_width=440)
        self.win = win
        self.week_view = week_view
        self.week = week_view.week
        self.entry = entry
        self._loading = True
        self._start_touched = False

        self.activities: list[Activity] = win.db.activities()
        if entry and entry.activity_id not in {a.id for a in self.activities}:
            archived = win.db.activity(entry.activity_id)
            if archived:
                self.activities.append(archived)

        page = Adw.PreferencesPage()
        group = Adw.PreferencesGroup()
        page.add(group)

        self.act_row = Adw.ComboRow(
            title="Atividade", model=Gtk.StringList.new([a.name for a in self.activities])
        )
        days = [self.week + dt.timedelta(days=i) for i in range(7)]
        self.day_row = Adw.ComboRow(
            title="Dia",
            model=Gtk.StringList.new([f"{WEEKDAYS_LONG[d.weekday()]}, {d.day:02d}/{d.month:02d}" for d in days]),
        )
        self.start_row = Adw.EntryRow(title="Início (ex.: 7:30)")
        self.dur_row = Adw.SpinRow.new_with_range(5, 720, 5)
        self.dur_row.set_title("Duração (minutos)")
        for row in (self.act_row, self.day_row, self.start_row, self.dur_row):
            group.add(row)

        self.status_row = None
        if entry:
            self.status_row = Adw.ComboRow(
                title="Situação", model=Gtk.StringList.new([label for _, label in STATUSES])
            )
            group.add(self.status_row)
            danger = Adw.PreferencesGroup()
            delete_row = Adw.ButtonRow(title="Excluir bloco", css_classes=["destructive-action"])
            delete_row.connect("activated", lambda *_: self._delete())
            danger.add(delete_row)
            page.add(danger)

        save, _ = _dialog_shell(self, page)
        save.connect("clicked", lambda *_: self._save())
        self.start_row.connect("entry-activated", lambda *_: self._save())
        self.start_row.connect("changed", self._on_start_changed)
        self.dur_row.connect("notify::value", lambda *_: self._update_end())
        self.act_row.connect("notify::selected", lambda *_: self._on_target_changed(True))
        self.day_row.connect("notify::selected", lambda *_: self._on_target_changed(False))

        self.day_row.set_selected(day.weekday())
        if entry:
            ids = [a.id for a in self.activities]
            self.act_row.set_selected(ids.index(entry.activity_id))
            self.start_row.set_text(fmt_hm(entry.start_min))
            self.dur_row.set_value(entry.duration_min)
            self.status_row.set_selected([s for s, _ in STATUSES].index(entry.status))
            self._start_touched = True
        self._loading = False
        if not entry:
            self._on_target_changed(True)
        self._update_end()

    # ----- comportamento -----

    def _activity(self) -> Activity:
        return self.activities[self.act_row.get_selected()]

    def _date(self) -> dt.date:
        return self.week + dt.timedelta(days=self.day_row.get_selected())

    def _on_start_changed(self, *_):
        self.start_row.remove_css_class("error")
        if not self._loading:
            self._start_touched = True
        self._update_end()

    def _on_target_changed(self, activity_changed: bool) -> None:
        if self._loading or self.entry:
            return
        act = self._activity()
        self._loading = True
        if activity_changed:
            self.dur_row.set_value(act.duration_min)
        if not self._start_touched:
            start = self.week_view.default_start(act.id, self._date(), int(self.dur_row.get_value()))
            self.start_row.set_text(fmt_hm(start))
        self._loading = False
        self._update_end()

    def _update_end(self) -> None:
        start = parse_hm(self.start_row.get_text())
        if start is None:
            self.dur_row.set_subtitle("")
            return
        end = start + int(self.dur_row.get_value())
        self.dur_row.set_subtitle(
            f"Termina às {fmt_hm(end)}" if end <= DAY_MINUTES else "Passa da meia-noite"
        )

    def _save(self) -> None:
        start = parse_hm(self.start_row.get_text())
        duration = int(self.dur_row.get_value())
        if start is None or start + duration > DAY_MINUTES:
            self.start_row.add_css_class("error")
            self.start_row.grab_focus()
            return
        db = self.win.db
        act = self._activity()
        date = self._date()
        if self.entry:
            db.update_entry(self.entry.id, act.id, date, start, duration)
            db.set_entry_status(self.entry.id, STATUSES[self.status_row.get_selected()][0])
            entry_id = self.entry.id
        else:
            entry_id = db.add_entry(act.id, date, start, duration)

        clash = [
            e for e in db.entries_between(date, date)
            if e.id != entry_id and e.status != "skipped" and e.start_min < start + duration and start < e.end_min
        ]
        self.close()
        self.win.refresh()
        if clash:
            other = db.activity(clash[0].activity_id)
            self.win.toast(f"Atenção: sobrepõe “{other.name}” ({fmt_hm(clash[0].start_min)})")

    def _delete(self) -> None:
        e = self.entry
        self.win.db.delete_entry(e.id)
        self.close()
        self.win.refresh()

        def undo():
            new_id = self.win.db.add_entry(e.activity_id, e.date, e.start_min, e.duration_min, e.origin, e.status)
            return new_id

        self.win.toast("Bloco excluído", undo=undo)


class ActivityDialog(Adw.Dialog):
    """Criar ou editar uma atividade fixa."""

    def __init__(self, win, activity: Activity | None = None) -> None:
        super().__init__(title="Editar atividade" if activity else "Nova atividade", content_width=420)
        self.win = win
        self.activity = activity

        page = Adw.PreferencesPage()
        group = Adw.PreferencesGroup()
        page.add(group)

        self.name_row = Adw.EntryRow(title="Nome")
        self.dur_row = Adw.SpinRow.new_with_range(5, 720, 5)
        self.dur_row.set_title("Duração padrão (minutos)")
        self.color_btn = Gtk.ColorDialogButton(
            dialog=Gtk.ColorDialog(with_alpha=False), valign=Gtk.Align.CENTER
        )
        color_row = Adw.ActionRow(title="Cor")
        color_row.add_suffix(self.color_btn)
        for row in (self.name_row, self.dur_row, color_row):
            group.add(row)

        if activity:
            self.name_row.set_text(activity.name)
            self.dur_row.set_value(activity.duration_min)
            self.color_btn.set_rgba(hex_to_rgba(activity.color))
            danger = Adw.PreferencesGroup()
            delete_row = Adw.ButtonRow(title="Excluir atividade", css_classes=["destructive-action"])
            delete_row.connect("activated", lambda *_: self._confirm_delete())
            danger.add(delete_row)
            page.add(danger)
        else:
            self.dur_row.set_value(60)
            self.color_btn.set_rgba(hex_to_rgba("#3584e4"))

        save, _ = _dialog_shell(self, page)
        save.connect("clicked", lambda *_: self._save())
        self.name_row.connect("entry-activated", lambda *_: self._save())
        self.name_row.connect("changed", lambda *_: self.name_row.remove_css_class("error"))

    def _save(self) -> None:
        name = self.name_row.get_text().strip()
        if not name:
            self.name_row.add_css_class("error")
            self.name_row.grab_focus()
            return
        duration = int(self.dur_row.get_value())
        color = rgba_to_hex(self.color_btn.get_rgba())
        if self.activity:
            self.win.db.update_activity(self.activity.id, name, duration, color)
        else:
            self.win.db.add_activity(name, duration, color)
        self.close()
        self.win.refresh()

    def _confirm_delete(self) -> None:
        alert = Adw.AlertDialog(
            heading=f"Excluir “{self.activity.name}”?",
            body="Ela some da lista e das sugestões. Os blocos que você já registrou continuam na agenda.",
        )
        alert.add_response("cancel", "Cancelar")
        alert.add_response("delete", "Excluir")
        alert.set_response_appearance("delete", Adw.ResponseAppearance.DESTRUCTIVE)
        alert.set_default_response("cancel")
        alert.connect("response", self._on_delete_response)
        alert.present(self)

    def _on_delete_response(self, _alert, response: str) -> None:
        if response != "delete":
            return
        self.win.db.delete_activity(self.activity.id)
        self.close()
        self.win.refresh()
        self.win.toast(f"“{self.activity.name}” excluída")


class SuggestionsDialog(Adw.Dialog):
    """Lista a semana sugerida, tudo pré-marcado: basta confirmar."""

    def __init__(self, win, suggestions, activities: dict[int, Activity], has_history: bool) -> None:
        super().__init__(title="Sugestões da semana", content_width=500, content_height=680)
        self.win = win
        self.items: list[tuple[Gtk.CheckButton, object]] = []

        if not suggestions:
            if has_history:
                desc = "Tudo o que você costuma fazer já está nesta semana (ou os dias já passaram)."
            else:
                desc = (
                    "Ainda não há histórico. Monte esta semana à mão; "
                    "a partir da próxima, o Planejá sugere com base nela."
                )
            status = Adw.StatusPage(icon_name="starred-symbolic", title="Nada para sugerir", description=desc)
            header = Adw.HeaderBar()
            toolbar = Adw.ToolbarView()
            toolbar.add_top_bar(header)
            toolbar.set_content(status)
            self.set_child(toolbar)
            return

        page = Adw.PreferencesPage()
        by_day = defaultdict(list)
        for s in suggestions:
            by_day[s.date].append(s)
        for day in sorted(by_day):
            group = Adw.PreferencesGroup(title=f"{WEEKDAYS_LONG[day.weekday()]}, {day.day:02d}/{day.month:02d}")
            for s in by_day[day]:
                act = activities[s.activity_id]
                row = Adw.ActionRow(title=act.name, use_markup=False)
                parts = [f"{fmt_hm(s.start_min)}–{fmt_hm(s.end_min)}", fmt_duration(s.duration_min)]
                weeks = "1 semana" if s.weeks_seen == 1 else f"{s.weeks_seen} semanas"
                parts.append(f"visto em {weeks}")
                if s.shifted_from is not None:
                    parts.append(f"movido de {fmt_hm(s.shifted_from)}")
                if s.conflict:
                    parts.append("⚠ conflita com outro bloco")
                row.set_subtitle(" · ".join(parts))
                check = Gtk.CheckButton(active=not s.conflict, valign=Gtk.Align.CENTER)
                check.connect("toggled", lambda *_: self._update_count())
                dot = Gtk.Box(css_classes=["color-dot", f"dot-{act.id}"], valign=Gtk.Align.CENTER)
                row.add_prefix(check)
                row.add_suffix(dot)
                row.set_activatable_widget(check)
                group.add(row)
                self.items.append((check, s))
            page.add(group)

        self.save, toolbar = _dialog_shell(self, page, "Confirmar")
        self.save.connect("clicked", lambda *_: self._confirm())

        bottom = Gtk.ActionBar()
        self.count = Gtk.Label(css_classes=["dim-label"])
        all_btn = Gtk.Button(label="Marcar todas", css_classes=["flat"])
        none_btn = Gtk.Button(label="Desmarcar todas", css_classes=["flat"])
        all_btn.connect("clicked", lambda *_: self._set_all(True))
        none_btn.connect("clicked", lambda *_: self._set_all(False))
        bottom.pack_start(all_btn)
        bottom.pack_start(none_btn)
        bottom.pack_end(self.count)
        toolbar.add_bottom_bar(bottom)
        self._update_count()

    def _set_all(self, value: bool) -> None:
        for check, _ in self.items:
            check.set_active(value)

    def _update_count(self) -> None:
        n = sum(1 for check, _ in self.items if check.get_active())
        self.count.set_label(f"{n} de {len(self.items)} selecionadas")
        self.save.set_sensitive(n > 0)
        self.save.set_label(f"Confirmar {n}" if n else "Confirmar")

    def _confirm(self) -> None:
        db = self.win.db
        ids = [
            db.add_entry(s.activity_id, s.date, s.start_min, s.duration_min, origin="suggested")
            for check, s in self.items
            if check.get_active()
        ]
        self.close()
        self.win.refresh()

        def undo():
            for entry_id in ids:
                db.delete_entry(entry_id)

        label = "1 bloco adicionado" if len(ids) == 1 else f"{len(ids)} blocos adicionados"
        self.win.toast(label, undo=undo)
