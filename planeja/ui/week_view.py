from __future__ import annotations

import datetime as dt
from collections import defaultdict

from gi.repository import Adw, GLib, Gtk

from planeja.i18n import _
from planeja.db import Entry
from planeja.suggest import (
    DUPLICATE_TOLERANCE_MIN,
    WINDOW_WEEKS,
    is_ready,
    learn_habits,
    planned_weeks,
    suggest_week,
)
from planeja.timeutil import (
    fmt_duration,
    fmt_hm,
    week_eyebrow,
    week_numbers,
    week_start,
    weekday_name,
)
from planeja.ui.dialogs import EntryDialog, SuggestionsDialog
from planeja.ui.style import current_palette


def _clear(box: Gtk.Box) -> None:
    while (child := box.get_first_child()) is not None:
        box.remove(child)


def _label(text: str = "", classes: list[str] | None = None, **kw) -> Gtk.Label:
    return Gtk.Label(label=text, xalign=0, css_classes=classes or [], **kw)


class WeekView(Gtk.Box):
    def __init__(self, win) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.win = win
        self.week = week_start(dt.date.today())
        self.entries: list[Entry] = []
        self.habit_starts: dict[tuple[int, int], list[int]] = {}

        # ----- barra: numeral da semana à esquerda, resumo e ações à direita -----
        bar = Gtk.Box(css_classes=["week-bar"])

        left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, valign=Gtk.Align.END, hexpand=True)
        self.eyebrow = _label(classes=["eyebrow"])
        self.numbers = _label(classes=["week-num"])
        left.append(self.eyebrow)
        left.append(self.numbers)

        right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16, valign=Gtk.Align.END, halign=Gtk.Align.END)
        stats = Gtk.Box(spacing=28, halign=Gtk.Align.END)
        self.stat_values = {}
        for key, title in (("blocks", _("BLOCOS")), ("planned", _("PLANEJADO")), ("done", _("FEITOS"))):
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            box.append(Gtk.Label(label=title, xalign=1, css_classes=["eyebrow"]))
            value = Gtk.Label(xalign=1, css_classes=["stat-value"])
            box.append(value)
            self.stat_values[key] = value
            stats.append(box)

        actions = Gtk.Box(spacing=8, halign=Gtk.Align.END)
        prev_btn = Gtk.Button(icon_name="go-previous-symbolic", tooltip_text=_("Semana anterior (Ctrl+←)"), css_classes=["outline"])
        next_btn = Gtk.Button(icon_name="go-next-symbolic", tooltip_text=_("Próxima semana (Ctrl+→)"), css_classes=["outline"])
        today_btn = Gtk.Button(label=_("Hoje"), tooltip_text=_("Ir para esta semana (Ctrl+T)"), css_classes=["outline"])
        prev_btn.connect("clicked", lambda *_: self.shift(-1))
        next_btn.connect("clicked", lambda *_: self.shift(1))
        today_btn.connect("clicked", lambda *_: self.go_today())
        suggest_btn = Gtk.Button(
            css_classes=["suggested-action", "pill"],
            tooltip_text=_("Montar a semana com base nos seus horários habituais"),
        )
        suggest_btn.set_child(Adw.ButtonContent(icon_name="starred-symbolic", label=_("Sugerir semana")))
        suggest_btn.connect("clicked", lambda *_: self.open_suggestions())
        for w in (prev_btn, next_btn, today_btn, suggest_btn):
            actions.append(w)

        right.append(stats)
        right.append(actions)
        bar.append(left)
        bar.append(right)
        self.append(bar)

        # ----- grade -----
        self.columns = Gtk.Box(homogeneous=True, css_classes=["week-grid"])
        scroller = Gtk.ScrolledWindow(vexpand=True, child=self.columns)
        self.append(scroller)

    # ---------- navegação ----------

    def shift(self, weeks: int) -> None:
        self.week += dt.timedelta(weeks=weeks)
        self.refresh()

    def go_today(self) -> None:
        self.week = week_start(dt.date.today())
        self.refresh()

    # ---------- dados auxiliares ----------

    def _history(self) -> list[Entry]:
        start = self.week - dt.timedelta(weeks=WINDOW_WEEKS)
        return self.win.db.entries_between(start, self.week - dt.timedelta(days=1))

    def default_start(self, activity_id: int, day: dt.date, duration: int, ignore_id: int | None = None) -> int:
        """Horário inicial proposto ao adicionar um bloco: hábito aprendido, senão após o último bloco."""
        taken = [
            e for e in self.entries if e.date == day and e.status != "skipped" and e.id != ignore_id
        ]
        for start in self.habit_starts.get((activity_id, day.weekday()), []):
            if not any(
                e.activity_id == activity_id and abs(e.start_min - start) <= DUPLICATE_TOLERANCE_MIN
                for e in taken
            ):
                return start
        if taken:
            return min(max(e.end_min for e in taken), 24 * 60 - duration)
        return 8 * 60

    # ---------- montagem ----------

    def refresh(self) -> None:
        db = self.win.db
        end = self.week + dt.timedelta(days=6)
        self.entries = db.entries_between(self.week, end)
        acts = {a.id: a for a in db.activities(include_archived=True)}

        # O algoritmo só entra em ação com 1 mês planejado (MIN_HISTORY_WEEKS).
        self.habit_starts = defaultdict(list)
        history = self._history()
        if is_ready(history, self.week):
            for h in learn_habits(history, self.week):
                self.habit_starts[(h.activity_id, h.weekday)].append(h.start_min)

        self.eyebrow.set_label(week_eyebrow(self.week))
        self.numbers.set_label(week_numbers(self.week))
        active = [e for e in self.entries if e.status != "skipped"]
        self.stat_values["blocks"].set_label(str(len(active)))
        self.stat_values["planned"].set_label(fmt_duration(sum(e.duration_min for e in active)) if active else "0h")
        self.stat_values["done"].set_label(str(sum(1 for e in self.entries if e.status == "done")))

        by_day: dict[dt.date, list[Entry]] = defaultdict(list)
        for e in self.entries:
            by_day[e.date].append(e)

        _clear(self.columns)
        today = dt.date.today()
        for i in range(7):
            day = self.week + dt.timedelta(days=i)
            self.columns.append(self._day_column(day, by_day.get(day, []), acts, day == today))

    def _day_column(self, day: dt.date, entries: list[Entry], acts, is_today: bool) -> Gtk.Widget:
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, css_classes=["day-column"])
        col.set_size_request(150, -1)

        head = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, css_classes=["day-head"])
        if is_today:
            head.add_css_class("today")
        head.append(_label(weekday_name(day).upper(), ["eyebrow"]))
        row = Gtk.Box()
        row.append(_label(f"{day.day:02d}", ["day-num"], hexpand=True))
        load = sum(e.duration_min for e in entries if e.status != "skipped")
        row.append(Gtk.Label(label=fmt_duration(load) if load else _("livre"), css_classes=["day-load"],
                             valign=Gtk.Align.END, margin_bottom=3))
        head.append(row)
        col.append(head)

        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, css_classes=["day-body"])
        for e in entries:
            act = acts.get(e.activity_id)
            if act:
                body.append(self._card(e, act))

        add_btn = Gtk.Button(css_classes=["flat", "add-btn"], halign=Gtk.Align.START, tooltip_text=_("Adicionar bloco"))
        add_btn.set_child(Adw.ButtonContent(icon_name="list-add-symbolic", label=_("Adicionar")))
        add_btn.connect("clicked", lambda *_: self.open_entry(day))
        body.append(add_btn)
        col.append(body)
        return col

    def _card(self, entry: Entry, act) -> Gtk.Widget:
        card = Gtk.Box(spacing=10, css_classes=["entry-card", f"act-{act.id}", entry.status])

        button = Gtk.Button(hexpand=True)
        inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        time_row = Gtk.Box(spacing=6)
        time_row.append(Gtk.Box(css_classes=["mark", f"mark-{act.id}"], valign=Gtk.Align.CENTER))
        time_row.append(_label(f"{fmt_hm(entry.start_min)}–{fmt_hm(entry.end_min)}", ["entry-time"]))
        inner.append(time_row)
        title = _label(act.name, ["entry-title"], wrap=True)
        if entry.status == "skipped":
            danger = current_palette()["danger"]
            title.set_markup(
                f'<span strikethrough="true" strikethrough_color="{danger}">{GLib.markup_escape_text(act.name)}</span>'
            )
        inner.append(title)
        button.set_child(inner)
        tip = {"done": _("Feito"), "skipped": _("Pulado")}.get(entry.status, _("Planejado"))
        if entry.origin == "suggested":
            tip = _("{status} · veio de sugestão").format(status=tip)
        button.set_tooltip_text(_("{status} — clique para editar").format(status=tip))
        button.connect("clicked", lambda *_: self.open_entry(entry.date, entry))

        check = Gtk.CheckButton(active=entry.status == "done", valign=Gtk.Align.START,
                                tooltip_text=_("Marcar como feito"))
        check.connect("toggled", self._on_check, entry.id)

        card.append(button)
        card.append(check)
        return card

    def _on_check(self, check: Gtk.CheckButton, entry_id: int) -> None:
        self.win.db.set_entry_status(entry_id, "done" if check.get_active() else "planned")
        self.win.refresh_later()

    # ---------- diálogos ----------

    def open_entry(self, day: dt.date, entry: Entry | None = None) -> None:
        EntryDialog(self.win, self, day, entry).present(self.win)

    def open_suggestions(self) -> None:
        db = self.win.db
        history = self._history()
        weeks = planned_weeks(history, self.week)
        suggestions = []
        if is_ready(history, self.week):
            active_ids = {a.id for a in db.activities()}
            suggestions = suggest_week(
                history, self.entries, self.week, active_ids, skip_before=dt.date.today()
            )
        acts = {a.id: a for a in db.activities(include_archived=True)}
        SuggestionsDialog(self.win, suggestions, acts, weeks_planned=weeks).present(self.win)
