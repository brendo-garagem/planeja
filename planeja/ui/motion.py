"""Sistema de movimento do Planejá.

Referências: as transições do Framer (ease-out exponencial, "stagger", whileHover/whileTap)
e os presets de mola do Figma Smart Animate (Gentle, Quick, Bouncy). Aqui viram as
ferramentas nativas do GTK: transições/keyframes em CSS, Gtk.Stack e Adw.SpringAnimation.

Regras de uso:
- Movimento explica uma mudança (de onde veio, para onde foi); nunca é enfeite em loop.
- Cada movimento dura no máximo SLOW (+ cascata); nada pisca ou se mexe sozinho.
- Com "reduzir animações" ligado no sistema (gtk-enable-animations = false), o GTK e o
  libadwaita mostram o estado final direto: não é preciso tratar à parte.
"""

from __future__ import annotations

from typing import Callable

from gi.repository import Adw, Gtk

# ---------- durações (ms) ----------
FAST = 160  # hover, troca de cor
BASE = 280  # contadores, número da semana
SLOW = 420  # troca de semana, entrada de cards
STAGGER = 40  # atraso entre cards na cascata
STAGGER_STEPS = 14  # a cascata para aqui (14 × 40 ms = 560 ms)

# ---------- curvas (CSS) ----------
EASE_OUT = "cubic-bezier(0.16, 1, 0.3, 1)"  # Framer "easeOut" exponencial: rápido e assenta
EASE_STANDARD = "cubic-bezier(0.2, 0, 0, 1)"  # mudanças de estado
EASE_POP = "cubic-bezier(0.34, 1.56, 0.64, 1)"  # passa um pouco do alvo e volta (mola em CSS)

# ---------- molas (presets do Figma: rigidez, amortecimento; massa 1) ----------
SPRINGS = {
    "gentle": (100, 15),
    "quick": (300, 20),
    "bouncy": (600, 15),
}


def spring(name: str = "quick") -> Adw.SpringParams:
    stiffness, damping = SPRINGS[name]
    return Adw.SpringParams.new_full(damping, 1.0, stiffness)


def stagger_class(index: int) -> str:
    """Classe CSS com o atraso da cascata (d0…d14)."""
    return f"d{max(0, min(index, STAGGER_STEPS))}"


def count_to(widget: Gtk.Widget, start: float, end: float, apply: Callable[[float], None],
             duration: int = BASE + 200) -> Adw.TimedAnimation | None:
    """Anima um número (contador) de start até end, chamando apply(valor) a cada quadro."""
    if start == end:
        apply(end)
        return None
    target = Adw.CallbackAnimationTarget.new(apply)
    anim = Adw.TimedAnimation.new(widget, start, end, duration, target)
    anim.set_easing(Adw.Easing.EASE_OUT_CUBIC)
    anim.play()
    return anim


def css() -> str:
    """Regras de movimento (keyframes e transições) usadas pela interface."""
    delays = "\n".join(
        f".entry-card.enter.d{i} {{ animation-delay: {i * STAGGER}ms; }}" for i in range(1, STAGGER_STEPS + 1)
    )
    return f"""
/* ---------- movimento ---------- */
@keyframes card-in {{
  from {{ opacity: 0; transform: translateY(24px) scale(0.94); }}
  to {{ opacity: 1; transform: none; }}
}}
@keyframes check-pop {{
  0% {{ transform: scale(0.4); }}
  55% {{ transform: scale(1.35); }}
  100% {{ transform: scale(1); }}
}}
.entry-card {{
  transition: opacity {BASE}ms {EASE_STANDARD}, background-color {FAST}ms ease-out,
              transform {BASE}ms {EASE_POP}, box-shadow {BASE}ms {EASE_OUT};
}}
.entry-card:hover {{ transform: translateY(-3px) scale(1.015); box-shadow: 0 8px 20px -10px rgba(0,0,0,0.45); }}
.entry-card.pressed {{ transform: scale(0.96); }}
.entry-card.enter {{ animation: card-in {SLOW + 40}ms {EASE_OUT} both; }}
{delays}
@keyframes done-flash {{
  0% {{ transform: scale(1); }}
  35% {{ transform: scale(1.04); }}
  100% {{ transform: scale(1); }}
}}
.entry-card.just-done {{ animation: done-flash {SLOW}ms {EASE_POP}; }}
.entry-card.just-done check {{ animation: check-pop {SLOW + 80}ms {EASE_POP}; }}

button.suggested-action, button.outline, button.chip {{
  transition: transform {FAST + 40}ms {EASE_OUT}, background-color {FAST}ms ease-out;
}}
button.suggested-action:hover {{ transform: translateY(-2px); box-shadow: 0 6px 16px -8px rgba(0,0,0,0.4); }}
button.suggested-action:active, button.outline:active, button.chip:active {{ transform: scale(0.92); }}

button.add-btn image {{ transition: transform {BASE + 40}ms {EASE_POP}; }}
button.add-btn:hover image {{ transform: rotate(90deg); }}
"""
