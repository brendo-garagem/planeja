"""Funções de data e hora usadas no app inteiro (sem GTK), no idioma do sistema."""

from __future__ import annotations

import datetime as dt
import re

from planeja import i18n
from planeja.i18n import _


def week_start(day: dt.date) -> dt.date:
    """Segunda-feira da semana que contém `day`."""
    return day - dt.timedelta(days=day.weekday())


def fmt_hm(minutes: int) -> str:
    minutes = int(minutes)
    if minutes >= 24 * 60:
        return "24:00"
    minutes = max(0, minutes)
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def fmt_duration(minutes: int) -> str:
    h, m = divmod(int(minutes), 60)
    if h and m:
        return f"{h}h{m:02d}"
    if h:
        return f"{h}h"
    return f"{m} min"


def parse_hm(text: str) -> int | None:
    """Aceita '7', '07', '730', '0730', '7:30', '7h30', '7h'. Devolve minutos ou None."""
    t = text.strip().lower().replace(" ", "")
    if not t:
        return None
    m = re.fullmatch(r"(\d{1,2})[:h](\d{2})?", t)
    if m:
        h, mi = int(m.group(1)), int(m.group(2) or 0)
    elif re.fullmatch(r"\d{1,2}", t):
        h, mi = int(t), 0
    elif re.fullmatch(r"\d{3,4}", t):
        h, mi = int(t[:-2]), int(t[-2:])
    else:
        return None
    if 0 <= h <= 23 and 0 <= mi <= 59:
        return h * 60 + mi
    return None


def weekday_name(day: dt.date) -> str:
    """'Quarta' / 'Wednesday'."""
    return i18n.WEEKDAYS[i18n.LANG][day.weekday()]


def fmt_day_long(day: dt.date) -> str:
    """'Quarta-feira, 23/12' / 'Wednesday, Dec 23'."""
    name = i18n.WEEKDAYS_LONG[i18n.LANG][day.weekday()]
    if i18n.LANG == "pt":
        return f"{name}, {day.day:02d}/{day.month:02d}"
    return f"{name}, {i18n.MONTHS_SHORT['en'][day.month - 1]} {day.day}"


def week_numbers(start: dt.date) -> str:
    """'21–27': os dias da semana, para o numeral grande."""
    end = start + dt.timedelta(days=6)
    return f"{start.day:02d}–{end.day:02d}"


def week_eyebrow(start: dt.date) -> str:
    """'SEMANA 52 · DEZEMBRO 2026' ou 'SEMANA 53 · DEZ 2026 – JAN 2027'."""
    end = start + dt.timedelta(days=6)
    num = start.isocalendar().week
    months, short = i18n.MONTHS[i18n.LANG], i18n.MONTHS_SHORT[i18n.LANG]
    if start.month == end.month:
        when = f"{months[start.month - 1]} {start.year}"
    elif start.year == end.year:
        when = f"{short[start.month - 1]} – {short[end.month - 1]} {end.year}"
    else:
        when = f"{short[start.month - 1]} {start.year} – {short[end.month - 1]} {end.year}"
    return _("Semana {num} · {when}").format(num=num, when=when).upper()
