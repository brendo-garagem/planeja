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
from planeja.ui import motion
from planeja.ui.style import current_palette


def _label(text: str = "", classes: list[str] | None = None, **kw) -> Gtk.Label:
    return Gtk.Label(label=text, xalign=0, css_classes=classes or [], **kw)


class WeekView(Gtk.Box):
    def __init__(self, win) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.win = win
        self.week = week_start(dt.date.today())
        self.entries: list[Entry] = []
        self.habit_starts: dict[tuple[int, int], list[int]] = {}
        self.highlight_ids: set[int] = set()  # blocos recém-criados: entram com animação
        self._first_paint = True
        self._stats_now = {"blocks": 0, "planned": 0, "done": 0}
        self._stat_anims = {}

        # ----- barra: numeral da semana à esquerda, resumo e ações à direita -----
        bar = Gtk.Box(css_classes=["week-bar"])

        left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, valign=Gtk.Align.END, hexpand=True)
        # Rótulo e numeral ficam em pilhas: ao trocar de semana o número "rola" (como um contador).
        self.eyebrow_stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE,
                                       transition_duration=motion.BASE, hhomogeneous=False, halign=Gtk.Align.START)
        self.numbers_stack = Gtk.Stack(transition_duration=motion.BASE + 60, hhomogeneous=False,
                                       vhomogeneous=True, halign=Gtk.Align.START)
        left.append(self.eyebrow_stack)
        left.append(self.numbers_stack)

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

        # ----- grade: cada semana é uma página; trocar de semana desliza para o lado -----
        self.pages = Gtk.Stack(transition_duration=motion.SLOW, hhomogeneous=True, vhomogeneous=False)
        self.columns: Gtk.Box | None = None
        scroller = Gtk.ScrolledWindow(vexpand=True, child=self.pages)
        self.append(scroller)

    # ---------- navegação ----------

    def shift(self, weeks: int) -> None:
        self.week += dt.timedelta(weeks=weeks)
        self.refresh(direction=weeks)

    def go_today(self) -> None:
        target = week_start(dt.date.today())
        direction = (target - self.week).days // 7
        self.week = target
        self.refresh(direction=direction)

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

    def refresh(self, direction: int = 0) -> None:
        """Remonta a semana. direction > 0: veio da seta "próxima" (desliza para a esquerda);
        < 0: da "anterior"; 0: atualização no lugar, sem transição de página."""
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

        self._swap_label(self.eyebrow_stack, week_eyebrow(self.week), ["eyebrow"], direction, slide=False)
        self._swap_label(self.numbers_stack, week_numbers(self.week), ["week-num"], direction, slide=True)
        self._update_stats(animate=not self._first_paint)

        by_day: dict[dt.date, list[Entry]] = defaultdict(list)
        for e in self.entries:
            by_day[e.date].append(e)

        # Cascata de entrada: na primeira pintura e ao trocar de semana; nas atualizações no
        # lugar, só os blocos recém-criados (highlight_ids) entram animados.
        animate_all = self._first_paint or direction != 0
        grid = Gtk.Box(homogeneous=True, css_classes=["week-grid"])
        today = dt.date.today()
        for i in range(7):
            day = self.week + dt.timedelta(days=i)
            grid.append(self._day_column(day, by_day.get(day, []), acts, day == today, i, animate_all))
        self.highlight_ids = set()
        self._first_paint = False
        self._show_page(grid, direction)

    # ---------- transições ----------

    def _show_page(self, grid: Gtk.Box, direction: int) -> None:
        old = self.columns
        self.columns = grid
        self.pages.add_child(grid)
        if old is None or direction == 0:
            self.pages.set_transition_type(Gtk.StackTransitionType.NONE)
        else:
            self.pages.set_transition_type(Gtk.StackTransitionType.SLIDE_LEFT if direction > 0
                                           else Gtk.StackTransitionType.SLIDE_RIGHT)
        self.pages.set_visible_child(grid)
        if old is not None:
            self._remove_after_transition(self.pages, old)

    def _swap_label(self, stack: Gtk.Stack, text: str, classes: list[str], direction: int, slide: bool) -> None:
        current = stack.get_visible_child()
        if current is not None and current.get_label() == text:
            return
        label = _label(text, classes)
        stack.add_child(label)
        if current is None or direction == 0:
            stack.set_transition_type(Gtk.StackTransitionType.NONE)
        elif slide:  # próxima semana: o número sobe; anterior: desce (odômetro)
            stack.set_transition_type(Gtk.StackTransitionType.SLIDE_UP if direction > 0
                                      else Gtk.StackTransitionType.SLIDE_DOWN)
        else:
            stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        stack.set_visible_child(label)
        if current is not None:
            self._remove_after_transition(stack, current)

    @staticmethod
    def _remove_after_transition(stack: Gtk.Stack, old: Gtk.Widget) -> None:
        def done(*_a):
            if stack.get_transition_running():
                return
            stack.disconnect(handler)
            if old.get_parent() is stack:
                stack.remove(old)

        handler = stack.connect("notify::transition-running", done)
        if not stack.get_transition_running():  # sem transição (NONE ou animações desligadas)
            done()

    # ---------- resumo (contadores) ----------

    def _update_stats(self, animate: bool) -> None:
        active = [e for e in self.entries if e.status != "skipped"]
        values = {
            "blocks": len(active),
            "planned": sum(e.duration_min for e in active),
            "done": sum(1 for e in self.entries if e.status == "done"),
        }
        fmt = {
            "blocks": lambda v: str(int(v)),
            "planned": lambda v: fmt_duration(int(round(v / 5) * 5)) if v >= 1 else "0h",
            "done": lambda v: str(int(round(v))),
        }
        for key, end in values.items():
            label, start = self.stat_values[key], self._stats_now[key]
            self._stats_now[key] = end
            if not animate:
                label.set_label(fmt[key](end))
                continue
            self._stat_anims[key] = motion.count_to(
                label, start, end, lambda v, lb=label, f=fmt[key]: lb.set_label(f(v)))

    def _day_column(self, day: dt.date, entries: list[Entry], acts, is_today: bool,
                    col_index: int = 0, animate: bool = False) -> Gtk.Widget:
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
        for row, e in enumerate(entries):
            act = acts.get(e.activity_id)
            if act:
                card = self._card(e, act)
                if animate or e.id in self.highlight_ids:
                    # onda diagonal: cada coluna e cada linha atrasam um passo (stagger do Framer)
                    card.add_css_class("enter")
                    card.add_css_class(motion.stagger_class(col_index + row))
                body.append(card)

        add_btn = Gtk.Button(css_classes=["flat", "add-btn"], halign=Gtk.Align.START, tooltip_text=_("Adicionar bloco"))
        add_btn.set_child(Adw.ButtonContent(icon_name="list-add-symbolic", label=_("Adicionar")))
        add_btn.connect("clicked", lambda *_: self.open_entry(day))
        body.append(add_btn)
        col.append(body)
        return col

    def _card(self, entry: Entry, act) -> Gtk.Widget:
        card = Gtk.Box(spacing=10, css_classes=["entry-card", f"act-{act.id}", entry.status])
        card.set_cursor_from_name("pointer")  # mãozinha: o card inteiro é clicável
        # "whileTap": o card afunda um pouco enquanto está pressionado.
        press = Gtk.GestureClick(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        press.connect("pressed", lambda *_a: card.add_css_class("pressed"))
        press.connect("released", lambda *_a: card.remove_css_class("pressed"))
        press.connect("stopped", lambda *_a: card.remove_css_class("pressed"))
        card.add_controller(press)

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
        check.connect("toggled", self._on_check, entry.id, card)

        card.append(button)
        card.append(check)
        return card

    def _on_check(self, check: Gtk.CheckButton, entry_id: int, card: Gtk.Widget) -> None:
        """Marca/desmarca sem remontar a semana: o card esmaece e o ✓ dá um "pop"."""
        status = "done" if check.get_active() else "planned"
        self.win.db.set_entry_status(entry_id, status)
        for e in self.entries:
            if e.id == entry_id:
                e.status = status
        card.remove_css_class("enter")
        for s in ("planned", "done", "skipped"):
            card.remove_css_class(s)
        card.add_css_class(status)
        if status == "done":
            card.add_css_class("just-done")
            GLib.timeout_add(motion.SLOW + 200, lambda: card.remove_css_class("just-done") or False)
        self._update_stats(animate=True)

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
