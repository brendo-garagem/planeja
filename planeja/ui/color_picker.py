"""Seletor de cor padrão do Planejá: uma linha de bolinhas (11 cores + "outra cor").

Quando não cabe na largura, a linha rola para o lado: com a roda (Shift + roda), com o
touchpad ou clicando e arrastando. Arrastar não marca a cor onde o clique começou.
"""

from __future__ import annotations

import itertools
from typing import Callable

from gi.repository import Gdk, GLib, Gtk

from planeja.db import ACTIVITY_COLORS
from planeja.i18n import _
from planeja.ui.style import check_color, hex_to_rgba, rgba_to_hex

COLOR_NAMES = [
    _("Vermelho"), _("Laranja"), _("Amarelo"), _("Verde"), _("Verde-água"), _("Azul-claro"),
    _("Azul"), _("Roxo"), _("Rosa"), _("Marrom"), _("Cinza"),
]
DRAG_THRESHOLD = 6  # px antes de o clique virar arraste

_ids = itertools.count()
_custom_css = Gtk.CssProvider()
_custom_rules: dict[int, str] = {}
_installed = False


def _install() -> None:
    global _installed
    if not _installed:
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(), _custom_css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 2
        )
        _installed = True


class ColorPicker(Gtk.ScrolledWindow):
    def __init__(self, on_change: Callable[[str], None] | None = None) -> None:
        super().__init__(hscrollbar_policy=Gtk.PolicyType.AUTOMATIC,
                         vscrollbar_policy=Gtk.PolicyType.NEVER,
                         hexpand=True, css_classes=["color-picker"])
        _install()
        self.uid = next(_ids)
        self.on_change = on_change
        self.color: str | None = None
        self._busy = False
        self.buttons: dict[str, Gtk.ToggleButton] = {}

        # Margens internas: a bolinha cresce no hover e o anel da seleção fica por fora.
        row = Gtk.Box(spacing=14, margin_top=8, margin_bottom=10, margin_start=6, margin_end=6)
        first = None
        for i, (hexcolor, name) in enumerate(zip(ACTIVITY_COLORS, COLOR_NAMES)):
            btn = self._swatch([f"swatch-{i}"], name, first)
            first = first or btn
            btn.connect("toggled", self._on_toggled, hexcolor)
            self.buttons[hexcolor] = btn
            row.append(btn)

        # Última bolinha: "outra cor". Vazia com +; depois de escolhida, pinta com a cor.
        self.custom = self._swatch(["swatch-custom", f"swatch-custom-{self.uid}"], _("Outra cor"), first,
                                   icon="list-add-symbolic")
        self.custom_color: str | None = None
        self.custom.connect("clicked", self._on_custom_clicked)
        row.append(self.custom)
        self.set_child(row)

        # Clicar e arrastar rola a linha. Na fase de captura o gesto vê o arraste antes dos
        # botões; ao passar do limite ele "reivindica" o toque e o botão não é marcado.
        self._drag_start = 0.0
        self._dragging = False
        drag = Gtk.GestureDrag(button=1, propagation_phase=Gtk.PropagationPhase.CAPTURE)
        drag.connect("drag-begin", self._on_drag_begin)
        drag.connect("drag-update", self._on_drag_update)
        drag.connect("drag-end", self._on_drag_end)
        self.add_controller(drag)
        self.set_cursor_from_name("grab")

    def _swatch(self, classes, tooltip, group, icon="object-select-symbolic") -> Gtk.ToggleButton:
        btn = Gtk.ToggleButton(css_classes=["swatch", *classes], tooltip_text=tooltip, group=group,
                               halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER)
        btn.set_child(Gtk.Image(icon_name=icon, pixel_size=16))
        btn.set_cursor_from_name("pointer")
        btn.update_property([Gtk.AccessibleProperty.LABEL], [tooltip])
        return btn

    # ---------- arrastar para rolar ----------

    def _on_drag_begin(self, _gesture, _x, _y) -> None:
        self._drag_start = self.get_hadjustment().get_value()
        self._dragging = False

    def _on_drag_update(self, gesture, dx, _dy) -> None:
        adj = self.get_hadjustment()
        if adj.get_upper() - adj.get_page_size() <= 0:
            return  # tudo cabe: nada para rolar
        if not self._dragging and abs(dx) < DRAG_THRESHOLD:
            return
        if not self._dragging:
            self._dragging = True
            gesture.set_state(Gtk.EventSequenceState.CLAIMED)
            self.set_cursor_from_name("grabbing")
        adj.set_value(self._drag_start - dx)

    def _on_drag_end(self, _gesture, _dx, _dy) -> None:
        self._dragging = False
        self.set_cursor_from_name("grab")

    def _scroll_to(self, btn: Gtk.Widget) -> bool:
        ok, rect = btn.compute_bounds(self.get_child())
        if ok:
            adj = self.get_hadjustment()
            left, right = rect.get_x(), rect.get_x() + rect.get_width()
            if left < adj.get_value():
                adj.set_value(left - 12)
            elif right > adj.get_value() + adj.get_page_size():
                adj.set_value(right - adj.get_page_size() + 12)
        return False

    # ---------- API ----------

    def get_color(self) -> str | None:
        return self.color

    def set_color(self, hexcolor: str) -> None:
        """Seleciona a cor sem disparar on_change."""
        self._busy = True
        self.color = hexcolor.lower()
        btn = self.buttons.get(self.color)
        if btn:
            btn.set_active(True)
        else:
            self._paint_custom(self.color)
            self.custom.set_active(True)
            btn = self.custom
        self._busy = False
        GLib.idle_add(self._scroll_to, btn)  # cor escolhida sempre à vista

    # ---------- interno ----------

    def _emit(self) -> None:
        if self.on_change and not self._busy:
            self.on_change(self.color)

    def _on_toggled(self, btn: Gtk.ToggleButton, hexcolor: str) -> None:
        if btn.get_active() and not self._busy:
            self.color = hexcolor
            self._emit()

    def _paint_custom(self, hexcolor: str) -> None:
        self.custom_color = hexcolor
        self.custom.add_css_class("filled")
        self.custom.get_child().set_from_icon_name("object-select-symbolic")
        _custom_rules[self.uid] = (
            f".swatch-custom-{self.uid}.filled {{ background-color: {hexcolor}; border: none; }}"
            f".swatch-custom-{self.uid}.filled image {{ color: {check_color(hexcolor)}; }}"
        )
        _custom_css.load_from_string("\n".join(_custom_rules.values()))

    def _on_custom_clicked(self, _btn) -> None:
        if self._busy:
            return
        previous = self.color
        initial = hex_to_rgba(self.custom_color or self.color or ACTIVITY_COLORS[0])
        dialog = Gtk.ColorDialog(with_alpha=False, title=_("Outra cor"))

        def done(dlg, result):
            try:
                rgba = dlg.choose_rgba_finish(result)
            except Exception:  # cancelado
                rgba = None
            if rgba is None:
                if previous:
                    self.set_color(previous)
                return
            self.color = rgba_to_hex(rgba)
            self._busy = True
            self._paint_custom(self.color)
            self.custom.set_active(True)
            self._busy = False
            self._emit()

        dialog.choose_rgba(self.get_root(), initial, None, done)
