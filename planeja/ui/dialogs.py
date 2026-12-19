from __future__ import annotations

import datetime as dt
from collections import defaultdict

from gi.repository import Adw, Gtk

from planeja.db import Activity, Entry
from planeja.i18n import _
from planeja.suggest import MIN_HISTORY_WEEKS
from planeja.timeutil import fmt_day_long, fmt_duration, fmt_hm, parse_hm
from planeja.ui.color_picker import ColorPicker

DAY_MINUTES = 24 * 60
STATUSES = [("planned", _("Planejado")), ("done", _("Feito")), ("skipped", _("Pulado"))]


def _dialog_shell(dialog: Adw.Dialog, content: Gtk.Widget, save_label: str | None = None):
    """Cabeçalho Cancelar/Salvar + conteúdo. Devolve o botão de salvar."""
    header = Adw.HeaderBar(show_start_title_buttons=False, show_end_title_buttons=False)
    save_label = save_label or _("Salvar")
    cancel = Gtk.Button(label=_("Cancelar"))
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
        super().__init__(title=_("Editar bloco") if entry else _("Novo bloco"), content_width=440)
        self.win = win
        self.week_view = week_view
        self.week = week_view.week
        self.entry = entry
        self._loading = True
        self._start_touched = False
        self._dur_touched = bool(entry)

        page = Adw.PreferencesPage()
        name_group = Adw.PreferencesGroup()
        page.add(name_group)
        self.name_group = name_group

        # Atividade: texto livre; as atividades salvas viram atalhos logo abaixo.
        self.act_row = Adw.EntryRow(title=_("Atividade"))
        name_group.add(self.act_row)
        saved = win.db.activities()
        if saved:
            chips = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, max_children_per_line=6,
                                column_spacing=6, row_spacing=6, margin_top=10)
            for a in saved:
                chip = Gtk.Button(css_classes=["chip"])
                box = Gtk.Box(spacing=6)
                box.append(Gtk.Box(css_classes=["mark", f"mark-{a.id}"], valign=Gtk.Align.CENTER))
                box.append(Gtk.Label(label=a.name))
                chip.set_child(box)
                chip.connect("clicked", lambda _b, n=a.name: self._pick(n))
                chips.append(chip)
            name_group.add(chips)

        # Cor: organiza as coisas por cor. Vale para todos os blocos da atividade.
        self.color = None
        self._color_touched = False
        color_group = Adw.PreferencesGroup(title=_("Cor"))
        page.add(color_group)
        self.color_group = color_group
        self.picker = ColorPicker(on_change=self._on_color_picked)
        color_group.add(self.picker)

        group = Adw.PreferencesGroup()
        page.add(group)
        days = [self.week + dt.timedelta(days=i) for i in range(7)]
        self.day_row = Adw.ComboRow(
            title=_("Dia"),
            model=Gtk.StringList.new([fmt_day_long(d) for d in days]),
        )
        self.start_row = Adw.EntryRow(title=_("Início (ex.: 7:30)"))
        self.dur_row = Adw.SpinRow.new_with_range(5, 720, 5)
        self.dur_row.set_title(_("Duração (minutos)"))
        for row in (self.day_row, self.start_row, self.dur_row):
            group.add(row)

        self.status_row = None
        if entry:
            self.status_row = Adw.ComboRow(
                title=_("Situação"), model=Gtk.StringList.new([label for _, label in STATUSES])
            )
            group.add(self.status_row)
            danger = Adw.PreferencesGroup()
            delete_row = Adw.ButtonRow(title=_("Excluir bloco"), css_classes=["destructive-action"])
            delete_row.connect("activated", lambda *_: self._delete())
            danger.add(delete_row)
            page.add(danger)

        save, _toolbar = _dialog_shell(self, page)
        save.connect("clicked", lambda *_: self._save())
        self.start_row.connect("entry-activated", lambda *_: self._save())
        self.start_row.connect("changed", self._on_start_changed)
        self.dur_row.connect("notify::value", self._on_dur_changed)
        self.act_row.connect("changed", lambda *_: self._on_target_changed(True))
        self.act_row.connect("entry-activated", lambda *_: self._save())
        self.day_row.connect("notify::selected", lambda *_: self._on_target_changed(False))

        self.day_row.set_selected(day.weekday())
        if entry:
            current = win.db.activity(entry.activity_id)
            self.act_row.set_text(current.name if current else "")
            self.start_row.set_text(fmt_hm(entry.start_min))
            self.dur_row.set_value(entry.duration_min)
            self.status_row.set_selected([s for s, _ in STATUSES].index(entry.status))
            self._start_touched = True
        if not entry:
            self.dur_row.set_value(60)
        self._loading = False
        if not entry:
            self._on_target_changed(True)
        # Foco inicial no campo Atividade: é o que a pessoa vai digitar, e evita que a
        # linha de cores role sozinha até um botão que recebesse o foco.
        self.set_focus(self.act_row)
        self._update_end()
        self._update_hint()

    # ----- comportamento -----

    def _activity(self) -> Activity | None:
        """A atividade salva com o nome digitado, ou None se for nova."""
        return self.win.db.find_activity(self.act_row.get_text())

    def _set_color(self, hexcolor: str, from_user: bool) -> None:
        self.color = hexcolor.lower()
        if not from_user:
            self.picker.set_color(self.color)
        else:
            self._color_touched = True
        self._update_color_hint()

    def _on_color_picked(self, hexcolor: str) -> None:
        self._set_color(hexcolor, from_user=True)

    def _update_color_hint(self) -> None:
        act = self._activity()
        if act and self.color and act.color.lower() != self.color:
            self.color_group.set_description(_("A nova cor vale para todos os blocos de “{name}”.").format(name=act.name))
        else:
            self.color_group.set_description("")

    def _pick(self, name: str) -> None:
        self.act_row.set_text(name)
        self.act_row.set_position(-1)
        self.start_row.grab_focus()

    def _on_dur_changed(self, *_):
        if not self._loading:
            self._dur_touched = True
        self._update_end()

    def _update_hint(self) -> None:
        name = self.act_row.get_text().strip()
        self.act_row.remove_css_class("error")
        if name and not self._activity():
            self.name_group.set_description(
                _("“{name}” é nova: ela vai ser salva nas suas atividades com a duração abaixo.").format(name=name)
            )
        else:
            self.name_group.set_description(_("Digite qualquer atividade ou escolha uma das salvas."))

    def _date(self) -> dt.date:
        return self.week + dt.timedelta(days=self.day_row.get_selected())

    def _on_start_changed(self, *_):
        self.start_row.remove_css_class("error")
        if not self._loading:
            self._start_touched = True
        self._update_end()

    def _on_target_changed(self, activity_changed: bool) -> None:
        if activity_changed:
            self._update_hint()
            if not self._color_touched:
                act = self._activity()
                self._set_color(act.color if act else self.win.db.next_free_color(), from_user=False)
        if self._loading or self.entry:
            return
        act = self._activity()
        self._loading = True
        if activity_changed and act and not self._dur_touched:
            self.dur_row.set_value(act.duration_min)
        if not self._start_touched:
            start = self.week_view.default_start(act.id if act else -1, self._date(), int(self.dur_row.get_value()))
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
            _("Termina às {time}").format(time=fmt_hm(end)) if end <= DAY_MINUTES else _("Passa da meia-noite")
        )

    def _save(self) -> None:
        start = parse_hm(self.start_row.get_text())
        duration = int(self.dur_row.get_value())
        if start is None or start + duration > DAY_MINUTES:
            self.start_row.add_css_class("error")
            self.start_row.grab_focus()
            return
        name = self.act_row.get_text().strip()
        if not name:
            self.act_row.add_css_class("error")
            self.act_row.grab_focus()
            return
        db = self.win.db
        act = self._activity()
        created = None
        color = self.color or db.next_free_color()
        if act is None:
            new_id = db.add_activity(name, duration, color)
            act = db.activity(new_id)
            created = act.name
        else:
            if act.archived:
                db.unarchive_activity(act.id)
            if act.color.lower() != color:
                db.update_activity(act.id, act.name, act.duration_min, color)
        date = self._date()
        if self.entry:
            db.update_entry(self.entry.id, act.id, date, start, duration)
            db.set_entry_status(self.entry.id, STATUSES[self.status_row.get_selected()][0])
            entry_id = self.entry.id
        else:
            entry_id = db.add_entry(act.id, date, start, duration)
            self.week_view.highlight_ids = {entry_id}  # o bloco novo entra animado

        clash = [
            e for e in db.entries_between(date, date)
            if e.id != entry_id and e.status != "skipped" and e.start_min < start + duration and start < e.end_min
        ]
        self.close()
        self.win.refresh()
        if clash:
            other = db.activity(clash[0].activity_id)
            self.win.toast(_("Atenção: sobrepõe “{name}” ({time})").format(name=other.name, time=fmt_hm(clash[0].start_min)))
        elif created:
            self.win.toast(_("“{name}” salva nas suas atividades").format(name=created))

    def _delete(self) -> None:
        e = self.entry
        self.win.db.delete_entry(e.id)
        self.close()
        self.win.refresh()

        def undo():
            new_id = self.win.db.add_entry(e.activity_id, e.date, e.start_min, e.duration_min, e.origin, e.status)
            return new_id

        self.win.toast(_("Bloco excluído"), undo=undo)


class ActivityDialog(Adw.Dialog):
    """Criar ou editar uma atividade fixa."""

    def __init__(self, win, activity: Activity | None = None) -> None:
        super().__init__(title=_("Editar atividade") if activity else _("Nova atividade"), content_width=420)
        self.win = win
        self.activity = activity

        page = Adw.PreferencesPage()
        group = Adw.PreferencesGroup()
        page.add(group)

        self.name_row = Adw.EntryRow(title=_("Nome"))
        self.dur_row = Adw.SpinRow.new_with_range(5, 720, 5)
        self.dur_row.set_title(_("Duração padrão (minutos)"))
        for row in (self.name_row, self.dur_row):
            group.add(row)
        color_group = Adw.PreferencesGroup(title=_("Cor"))
        self.picker = ColorPicker()
        color_group.add(self.picker)
        page.add(color_group)

        if activity:
            self.name_row.set_text(activity.name)
            self.dur_row.set_value(activity.duration_min)
            self.picker.set_color(activity.color)
            danger = Adw.PreferencesGroup()
            delete_row = Adw.ButtonRow(title=_("Excluir atividade"), css_classes=["destructive-action"])
            delete_row.connect("activated", lambda *_: self._confirm_delete())
            danger.add(delete_row)
            page.add(danger)
        else:
            self.dur_row.set_value(60)
            self.picker.set_color(win.db.next_free_color())

        save, _toolbar = _dialog_shell(self, page)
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
        color = self.picker.get_color() or self.win.db.next_free_color()
        if self.activity:
            self.win.db.update_activity(self.activity.id, name, duration, color)
        else:
            self.win.db.add_activity(name, duration, color)
        self.close()
        self.win.refresh()

    def _confirm_delete(self) -> None:
        alert = Adw.AlertDialog(
            heading=_("Excluir “{name}”?").format(name=self.activity.name),
            body=_("Ela some da lista e das sugestões. Os blocos que você já registrou continuam na agenda."),
        )
        alert.add_response("cancel", _("Cancelar"))
        alert.add_response("delete", _("Excluir"))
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
        self.win.toast(_("“{name}” excluída").format(name=self.activity.name))


class SuggestionsDialog(Adw.Dialog):
    """Lista a semana sugerida, tudo pré-marcado: basta confirmar."""

    def __init__(self, win, suggestions, activities: dict[int, Activity], weeks_planned: int) -> None:
        super().__init__(title=_("Sugestões da semana"), content_width=500, content_height=680)
        self.win = win
        self.items: list[tuple[Gtk.CheckButton, object]] = []

        if weeks_planned < MIN_HISTORY_WEEKS or not suggestions:
            if weeks_planned < MIN_HISTORY_WEEKS:
                missing = MIN_HISTORY_WEEKS - weeks_planned
                title = _("Ainda aprendendo a sua rotina")
                desc = (
                    _("O Planejá sugere a semana depois de {needed} semanas planejadas, para entender a sua rotina. Você tem {have}.").format(
                        needed=MIN_HISTORY_WEEKS, have=weeks_planned)
                    + " "
                    + (_("Falta 1 semana.") if missing == 1 else _("Faltam {n} semanas.").format(n=missing))
                )
            else:
                title = _("Nada para sugerir")
                desc = _("Tudo o que você costuma fazer já está nesta semana (ou os dias já passaram).")
            status = Adw.StatusPage(icon_name="starred-symbolic", title=title, description=desc)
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
            group = Adw.PreferencesGroup(title=fmt_day_long(day))
            for s in by_day[day]:
                act = activities[s.activity_id]
                row = Adw.ActionRow(title=act.name, use_markup=False)
                parts = [f"{fmt_hm(s.start_min)}–{fmt_hm(s.end_min)}", fmt_duration(s.duration_min)]
                parts.append(_("visto em 1 semana") if s.weeks_seen == 1
                             else _("visto em {n} semanas").format(n=s.weeks_seen))
                if s.shifted_from is not None:
                    parts.append(_("movido de {time}").format(time=fmt_hm(s.shifted_from)))
                if s.conflict:
                    parts.append(_("⚠ conflita com outro bloco"))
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

        self.save, toolbar = _dialog_shell(self, page, _("Confirmar"))
        self.save.connect("clicked", lambda *_: self._confirm())

        bottom = Gtk.ActionBar()
        self.count = Gtk.Label(css_classes=["dim-label"])
        all_btn = Gtk.Button(label=_("Marcar todas"), css_classes=["flat"])
        none_btn = Gtk.Button(label=_("Desmarcar todas"), css_classes=["flat"])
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
        self.count.set_label(_("{n} de {total} selecionadas").format(n=n, total=len(self.items)))
        self.save.set_sensitive(n > 0)
        self.save.set_label(_("Confirmar {n}").format(n=n) if n else _("Confirmar"))

    def _confirm(self) -> None:
        db = self.win.db
        ids = [
            db.add_entry(s.activity_id, s.date, s.start_min, s.duration_min, origin="suggested")
            for check, s in self.items
            if check.get_active()
        ]
        self.close()
        self.win.week_view.highlight_ids = set(ids)  # os blocos confirmados entram em cascata
        self.win.refresh()

        def undo():
            for entry_id in ids:
                db.delete_entry(entry_id)

        label = _("1 bloco adicionado") if len(ids) == 1 else _("{n} blocos adicionados").format(n=len(ids))
        self.win.toast(label, undo=undo)
