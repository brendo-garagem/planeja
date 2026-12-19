"""Quando avisar de cada bloco (lógica pura, sem GTK)."""

from __future__ import annotations

import datetime as dt
from typing import Iterable

from planeja.db import Entry
from planeja.i18n import _

LEADS = [0, 5, 10, 15, 30]  # minutos de antecedência que a pessoa pode escolher
GRACE_MIN = 2  # se o app estava fechado na hora exata, ainda avisa por até 2 min


def reminder_key(e: Entry) -> tuple:
    return (e.id, e.date.isoformat(), e.start_min)


def due_reminders(
    entries: Iterable[Entry], today: dt.date, now_min: int, lead_min: int, sent: set
) -> list[Entry]:
    """Blocos de hoje, ainda planejados, cujo aviso cai agora e que ainda não foram avisados."""
    due = []
    for e in entries:
        if e.date != today or e.status != "planned" or reminder_key(e) in sent:
            continue
        at = max(0, e.start_min - lead_min)
        if at <= now_min < at + GRACE_MIN and now_min < e.end_min:
            due.append(e)
    return sorted(due, key=lambda e: e.start_min)


def reminder_text(lead_min: int, start_min: int, now_min: int) -> str:
    left = start_min - now_min
    if left <= 0:
        return _("Começa agora")
    if left == 1:
        return _("Começa em 1 minuto")
    return _("Começa em {n} minutos").format(n=left)
