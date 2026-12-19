"""Funções de data e hora usadas no app inteiro (sem GTK)."""

from __future__ import annotations

import datetime as dt
import re

WEEKDAYS_SHORT = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"]
WEEKDAYS_LONG = [
    "Segunda-feira",
    "Terça-feira",
    "Quarta-feira",
    "Quinta-feira",
    "Sexta-feira",
    "Sábado",
    "Domingo",
]
MONTHS_SHORT = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]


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


WEEKDAYS_PLAIN = ["Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado", "Domingo"]
MONTHS_LONG = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho",
               "agosto", "setembro", "outubro", "novembro", "dezembro"]


def week_numbers(start: dt.date) -> str:
    """'21–27': os dias da semana, para o numeral grande."""
    end = start + dt.timedelta(days=6)
    return f"{start.day:02d}–{end.day:02d}"


def week_eyebrow(start: dt.date) -> str:
    """'SEMANA 52 · DEZEMBRO 2026' ou 'SEMANA 53 · DEZ 2026 – JAN 2027'."""
    end = start + dt.timedelta(days=6)
    num = start.isocalendar().week
    if start.month == end.month:
        when = f"{MONTHS_LONG[start.month - 1]} {start.year}"
    elif start.year == end.year:
        when = f"{MONTHS_SHORT[start.month - 1]} – {MONTHS_SHORT[end.month - 1]} {end.year}"
    else:
        when = f"{MONTHS_SHORT[start.month - 1]} {start.year} – {MONTHS_SHORT[end.month - 1]} {end.year}"
    return f"Semana {num} · {when}".upper()


def fmt_week_title(start: dt.date) -> str:
    end = start + dt.timedelta(days=6)
    if start.month == end.month:
        return f"{start.day}–{end.day} {MONTHS_SHORT[end.month - 1]} {end.year}"
    if start.year == end.year:
        return f"{start.day} {MONTHS_SHORT[start.month - 1]} – {end.day} {MONTHS_SHORT[end.month - 1]} {end.year}"
    return (
        f"{start.day} {MONTHS_SHORT[start.month - 1]} {start.year} – "
        f"{end.day} {MONTHS_SHORT[end.month - 1]} {end.year}"
    )
