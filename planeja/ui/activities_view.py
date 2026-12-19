from __future__ import annotations

from gi.repository import Adw, Gtk

from planeja.i18n import _
from planeja.timeutil import fmt_duration
from planeja.ui.dialogs import ActivityDialog


class ActivitiesView(Adw.PreferencesPage):
    def __init__(self, win) -> None:
        super().__init__()
        self.win = win
        self.rows: list[Gtk.Widget] = []

        self.group = Adw.PreferencesGroup(
            title=_("Suas atividades"),
            description=_(
                "Tudo o que você já escreveu no planner, com a cor e a duração padrão. "
                "Toque em uma para mudar o nome, a cor ou a duração."
            ),
        )
        add_btn = Gtk.Button(css_classes=["flat"], valign=Gtk.Align.CENTER)
        add_btn.set_child(Adw.ButtonContent(icon_name="list-add-symbolic", label=_("Nova")))
        add_btn.connect("clicked", lambda *_: ActivityDialog(self.win).present(self.win))
        self.group.set_header_suffix(add_btn)
        self.add(self.group)

    def refresh(self) -> None:
        for row in self.rows:
            self.group.remove(row)
        self.rows = []

        activities = self.win.db.activities()
        if not activities:
            row = Adw.ActionRow(title=_("Nada aqui ainda. As atividades aparecem quando você escreve um bloco na semana."), use_markup=False)
            self.group.add(row)
            self.rows.append(row)
            return

        for act in activities:
            row = Adw.ActionRow(
                title=act.name,
                subtitle=_("Duração padrão: {duration}").format(duration=fmt_duration(act.duration_min)),
                use_markup=False,
                activatable=True,
            )
            row.add_prefix(Gtk.Box(css_classes=["color-dot", f"dot-{act.id}"], valign=Gtk.Align.CENTER))
            row.add_suffix(Gtk.Image(icon_name="go-next-symbolic"))
            row.connect("activated", lambda _r, a=act: ActivityDialog(self.win, a).present(self.win))
            self.group.add(row)
            self.rows.append(row)
