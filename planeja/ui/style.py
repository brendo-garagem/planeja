"""Identidade visual do Planejá (v3, "grade semanal") aplicada ao GTK/libadwaita.

Fonte da verdade: o guia de identidade (tokens.json). Aqui ficam só os valores que o app usa.
"""

from __future__ import annotations

import re

from gi.repository import Adw, Gdk, Gtk

from planeja.db import ACTIVITY_COLORS
from planeja.ui import motion

BRAND = "#ffd23f"
ON_BRAND = "#131313"

PALETTES = {
    "light": {
        "bg": "#f4f4f1", "surface": "#ffffff", "ink": "#131313", "muted": "#5f5f5a",
        "line": "#dcdcd6", "danger": "#c42b1c", "tint": 0.16, "tint_hover": 0.08, "card_muted": "#5f5f5a", "scrim": "rgba(0,0,0,0.5)",
    },
    "dark": {
        "bg": "#111111", "surface": "#1b1b1b", "ink": "#f2f2ee", "muted": "#a3a39d",
        "line": "#2e2e2c", "danger": "#ff7a66", "tint": 0.34, "tint_hover": 0.08, "card_muted": "#d2d2cc", "scrim": "rgba(0,0,0,0.6)",
    },
}

_HEX = re.compile(r"^#[0-9a-fA-F]{6}$")


def check_color(hexcolor: str) -> str:
    """Cor do ✓ dentro de uma bolinha de cor: escuro sobre cores claras, branco sobre as demais."""
    r, g, b = (int(hexcolor[i:i + 2], 16) / 255 for i in (1, 3, 5))
    return "#131313" if 0.2126 * r + 0.7152 * g + 0.0722 * b > 0.55 else "#ffffff"


def current_palette() -> dict:
    return PALETTES["dark" if Adw.StyleManager.get_default().get_dark() else "light"]


def _mix(color: str, base: str, alpha: float) -> str:
    c = [int(color[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(base[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x * alpha + y * (1 - alpha)):02x}" for x, y in zip(c, b))


def _app_css(p: dict) -> str:
    return f"""
:root {{
  --window-bg-color: {p['bg']}; --window-fg-color: {p['ink']};
  --view-bg-color: {p['surface']}; --view-fg-color: {p['ink']};
  --card-bg-color: {p['surface']}; --card-fg-color: {p['ink']};
  --headerbar-bg-color: {p['bg']}; --headerbar-fg-color: {p['ink']};
  --headerbar-backdrop-color: {p['bg']}; --headerbar-shade-color: transparent;
  --dialog-bg-color: {p['bg']}; --dialog-fg-color: {p['ink']};
  --popover-bg-color: {p['surface']}; --popover-fg-color: {p['ink']};
  --accent-bg-color: {BRAND}; --accent-fg-color: {ON_BRAND}; --accent-color: {p['ink']};
  --destructive-color: {p['danger']}; --error-color: {p['danger']};
}}
window, dialog, popover, toast {{ font-family: "Archivo", "Ubuntu Sans", sans-serif; }}
headerbar {{ box-shadow: none; }}

/* checkbox e radio: cheios em tinta, não em amarelo */
check:checked, radio:checked {{ background-color: {p['ink']}; color: {p['bg']}; }}

/* ação principal: a pílula amarela */
button.suggested-action {{ background-color: {BRAND}; color: {ON_BRAND}; font-weight: 700; }}
button.suggested-action:hover {{ background-color: shade({BRAND}, 1.04); }}
button.outline {{ background-color: {p['surface']}; border: 1px solid {p['line']}; border-radius: 6px; min-height: 34px; min-width: 34px; font-weight: 600; }}
button.outline.pill {{ border-radius: 999px; min-height: 44px; }}
button.outline:hover {{ background-color: shade({p['surface']}, 0.97); }}

/* aviso de Desfazer */
toast {{ background-color: {p['ink']}; color: {p['bg']}; border-radius: 999px; font-weight: 600; }}
toast button {{ background-color: {BRAND}; color: {ON_BRAND}; border-radius: 999px; font-weight: 700; }}

/* marca */
.welcome-title {{ font-size: 30px; font-weight: 800; font-variation-settings: "wdth" 112, "wght" 800; letter-spacing: -0.5px; }}
.wordmark {{ font-size: 18px; font-weight: 800; font-variation-settings: "wdth" 125, "wght" 800; letter-spacing: -0.5px; }}

/* rótulos em caixa alta */
.eyebrow {{ font-size: 11px; font-weight: 600; font-variation-settings: "wdth" 87.5, "wght" 600; letter-spacing: 1.3px; color: {p['muted']}; }}
.muted {{ color: {p['muted']}; }}
.tnum {{ font-feature-settings: "tnum"; }}

/* barra da semana */
.week-bar {{ margin: 20px 24px 20px 24px; }}
.week-num {{ font-size: 96px; font-weight: 800; font-variation-settings: "wdth" 125, "wght" 800; letter-spacing: -4px; font-feature-settings: "tnum"; }}
.stat-value {{ font-size: 22px; font-weight: 700; font-variation-settings: "wdth" 112, "wght" 700; font-feature-settings: "tnum"; }}

/* grade */
.week-grid {{ border-top: 2px solid {p['ink']}; margin: 0 24px 24px 24px; }}
.day-column:not(:first-child) {{ border-left: 1px solid {p['line']}; }}
.day-head {{ padding: 12px; border-bottom: 1px solid {p['line']}; }}
.day-head.today {{ background-color: {BRAND}; border-bottom-color: {BRAND}; }}
.day-head.today label {{ color: {ON_BRAND}; }}
.day-num {{ font-size: 40px; font-weight: 800; font-variation-settings: "wdth" 125, "wght" 800; letter-spacing: -1px; font-feature-settings: "tnum"; }}
.day-load {{ font-size: 12px; font-weight: 500; color: {p['muted']}; font-feature-settings: "tnum"; }}
.day-body {{ margin: 8px 12px 12px 12px; }}
button.add-btn {{ color: {p['muted']}; font-weight: 500; padding: 4px 2px; min-height: 28px; }}

/* cartão de bloco */
.entry-card {{ border-radius: 6px; padding: 10px 10px 10px 12px; transition: background-color 120ms ease-out; }}
.entry-card > button, .entry-card > button:hover, .entry-card > button:active {{ padding: 0; min-height: 0; background: none; box-shadow: none; }}
.entry-card .entry-time {{ font-size: 12px; font-weight: 500; color: {p['card_muted']}; font-feature-settings: "tnum"; }}
.entry-card .entry-title {{ font-weight: 600; }}
.entry-card check {{ border-radius: 999px; min-width: 16px; min-height: 16px; background: none; box-shadow: inset 0 0 0 1.5px {p['muted']}; }}
.entry-card check:checked {{ background-color: {p['ink']}; color: {p['bg']}; box-shadow: none; }}
.entry-card.done {{ opacity: 0.55; }}
.entry-card.skipped .entry-title {{ text-decoration-line: line-through; text-decoration-color: {p['danger']}; }}
button.swatch {{ min-width: 36px; min-height: 36px; padding: 0; border-radius: 999px; border: none; box-shadow: none; transition: transform 120ms ease-out, box-shadow 120ms ease-out; }}
button.swatch image {{ opacity: 0; }}
button.swatch:hover {{ transform: scale(1.12); box-shadow: 0 0 0 2px {p['bg']}, 0 0 0 4px alpha({p['ink']}, 0.22); }}
button.swatch:hover:not(:checked) image {{ opacity: 0.45; }}
button.swatch:checked image {{ opacity: 1; }}
button.swatch:checked, button.swatch:checked:hover {{ box-shadow: 0 0 0 2px {p['bg']}, 0 0 0 4px {p['ink']}; }}
button.swatch:active {{ transform: scale(0.94); }}
button.swatch:focus-visible {{ outline: 2px solid {p['ink']}; outline-offset: 3px; }}
button.swatch-custom {{ background-color: transparent; border: 1.5px dashed {p['muted']}; color: {p['muted']}; }}
button.swatch-custom image {{ opacity: 1; }}
button.swatch-custom:hover {{ background-color: alpha({p['ink']}, 0.08); border: 1.5px solid {p['ink']}; color: {p['ink']}; box-shadow: none; }}
button.swatch-custom:hover image {{ opacity: 1; }}
{"".join(f".swatch-{i} {{ background-color: {c}; }} .swatch-{i}:hover {{ background-color: shade({c}, 0.92); }} .swatch-{i} image {{ color: {check_color(c)}; }}" for i, c in enumerate(ACTIVITY_COLORS))}
button.chip {{ border-radius: 999px; padding: 4px 12px; min-height: 28px; background-color: {p['surface']}; border: 1px solid {p['line']}; font-weight: 500; }}
button.chip:hover {{ background-color: shade({p['surface']}, 0.96); }}
.mark {{ min-width: 8px; min-height: 8px; border-radius: 2px; }}
.color-dot {{ min-width: 12px; min-height: 12px; border-radius: 2px; }}
"""


class Theme:
    """CSS do app + cores por atividade; acompanha a troca entre claro e escuro."""

    def __init__(self) -> None:
        display = Gdk.Display.get_default()
        self.base = Gtk.CssProvider()
        self.acts = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_display(display, self.base, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        Gtk.StyleContext.add_provider_for_display(display, self.acts, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1)
        self._activities = []
        self.reload()

    def reload(self) -> None:
        self.base.load_from_string(_app_css(current_palette()) + motion.css())
        self.update_activities(self._activities)

    def update_activities(self, activities) -> None:
        self._activities = list(activities)
        p = current_palette()
        rules = []
        for a in self._activities:
            color = a.color if _HEX.match(a.color or "") else "#3b6cf6"
            tint = _mix(color, p["surface"], p["tint"])
            # Hover: o card "acende" um pouco (mais da cor da atividade).
            hover = _mix(color, p["surface"], p["tint"] + p["tint_hover"])
            rules.append(
                f".act-{a.id} {{ background-color: {tint}; }}"
                f".entry-card.act-{a.id}:hover {{ background-color: {hover}; }}"
                f".mark-{a.id}, .dot-{a.id} {{ background-color: {color}; }}"
            )
        self.acts.load_from_string("\n".join(rules))


def rgba_to_hex(rgba: Gdk.RGBA) -> str:
    return "#{:02x}{:02x}{:02x}".format(
        round(rgba.red * 255), round(rgba.green * 255), round(rgba.blue * 255)
    )


def hex_to_rgba(value: str) -> Gdk.RGBA:
    rgba = Gdk.RGBA()
    if not rgba.parse(value):
        rgba.parse("#3b6cf6")
    return rgba
