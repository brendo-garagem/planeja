"""Aprende os horários habituais de cada atividade e sugere a próxima semana.

Módulo puro (sem GTK, sem banco) para ser fácil de testar e ajustar.
Explicação completa do raciocínio em PLANO.md, seção "Algoritmo de sugestão".
"""

from __future__ import annotations

import datetime as dt
from collections import defaultdict
from dataclasses import dataclass
from typing import Iterable

from planeja.db import Entry
from planeja.timeutil import week_start

# Limiares ajustáveis após uso real.
WINDOW_WEEKS = 8  # quantas semanas para trás olhar
MIN_HISTORY_WEEKS = 4  # o algoritmo só roda com pelo menos 1 mês planejado antes
DECAY = 0.85  # peso de uma semana com k semanas de idade = DECAY ** k
CLUSTER_GAP_MIN = 60  # horários até essa distância são o "mesmo hábito"
MIN_FREQUENCY = 0.5  # fração (ponderada) das semanas em que o hábito precisa aparecer
CHOICE_DECAY = 0.6  # recência ao escolher ENTRE horários concorrentes da mesma atividade
SHIFT_LIMIT_MIN = 90  # quanto a sugestão pode ser deslocada para fugir de conflito
DUPLICATE_TOLERANCE_MIN = 90  # já existe a mesma atividade perto desse horário → não sugere
ROUND_TO_MIN = 5
DAY_MINUTES = 24 * 60


@dataclass
class Habit:
    activity_id: int
    weekday: int  # 0 = segunda
    start_min: int
    duration_min: int
    confidence: float  # 0..1, frequência ponderada
    weeks_seen: int


@dataclass
class Suggestion:
    activity_id: int
    date: dt.date
    start_min: int
    duration_min: int
    confidence: float
    weeks_seen: int
    conflict: bool = False  # não coube sem sobrepor algo
    shifted_from: int | None = None  # horário original, se foi deslocada

    @property
    def end_min(self) -> int:
        return self.start_min + self.duration_min


def _round(minutes: float) -> int:
    return int(round(minutes / ROUND_TO_MIN) * ROUND_TO_MIN)


def _weighted_median(pairs: list[tuple[float, float]]) -> float:
    """pairs = [(valor, peso)]."""
    pairs = sorted(pairs)
    half = sum(w for _, w in pairs) / 2
    acc = 0.0
    for value, w in pairs:
        acc += w
        if acc >= half:
            return value
    return pairs[-1][0]


def planned_weeks(history: Iterable[Entry], target_week: dt.date) -> int:
    """Quantas semanas antes da semana-alvo têm pelo menos um bloco planejado."""
    target_week = week_start(target_week)
    return len({week_start(e.date) for e in history if e.date < target_week})


def is_ready(history: Iterable[Entry], target_week: dt.date) -> bool:
    return planned_weeks(history, target_week) >= MIN_HISTORY_WEEKS


def learn_habits(history: Iterable[Entry], target_week: dt.date) -> list[Habit]:
    """Hábitos detectados nas WINDOW_WEEKS semanas anteriores a `target_week` (uma segunda)."""
    target_week = week_start(target_week)
    window_start = target_week - dt.timedelta(weeks=WINDOW_WEEKS)

    week_weight: dict[int, float] = {}  # idade da semana → peso (só semanas com uso)
    samples: dict[tuple[int, int], list[tuple[int, int, int, float]]] = defaultdict(list)

    for e in history:
        if not (window_start <= e.date < target_week):
            continue
        age = (target_week - week_start(e.date)).days // 7 - 1  # 0 = semana passada
        weight = DECAY**age
        week_weight[age] = weight  # qualquer bloco conta como "usei o app nessa semana"
        if e.status == "skipped":
            continue
        samples[(e.activity_id, e.date.weekday())].append(
            (e.start_min, e.duration_min, age, weight)
        )

    total_weight = sum(week_weight.values())
    if total_weight == 0:
        return []

    habits: list[Habit] = []
    for (activity_id, weekday), items in samples.items():
        items.sort()
        clusters: list[list[tuple[int, int, int, float]]] = []
        for item in items:
            if clusters:
                current = clusters[-1]
                mean = sum(s for s, *_ in current) / len(current)
                if item[0] - mean <= CLUSTER_GAP_MIN:
                    current.append(item)
                    continue
            clusters.append([item])

        # 1) Quantas vezes por dia a atividade costuma acontecer nesse dia da semana?
        #    Mediana ponderada da contagem por semana observada (semanas sem ela contam 0).
        per_week = defaultdict(int)
        for _, _, age, _ in items:
            per_week[age] += 1
        counts = [(per_week.get(age, 0), w) for age, w in week_weight.items()]
        expected = int(_weighted_median(counts))

        def frequency(cluster):
            return sum({age: w for _, _, age, w in cluster}.values()) / total_weight

        # Horários que, sozinhos, aparecem em ≥ MIN_FREQUENCY das semanas.
        frequent = sum(1 for c in clusters if frequency(c) >= MIN_FREQUENCY)
        slots = max(expected, frequent)
        if slots == 0:
            continue

        # 2) Quais horários? Os grupos competem com peso de recência forte,
        #    para que um hábito que mudou de horário seja seguido logo.
        def recency_score(cluster):
            return sum({age: CHOICE_DECAY**age for _, _, age, _ in cluster}.values())

        chosen = sorted(clusters, key=recency_score, reverse=True)[:slots]

        for cluster in chosen:
            weeks = {age for _, _, age, _ in cluster}
            confidence = min(1.0, max(frequency(cluster), MIN_FREQUENCY))
            start = _round(_weighted_median([(s, w) for s, _, _, w in cluster]))
            duration = max(ROUND_TO_MIN, _round(_weighted_median([(d, w) for _, d, _, w in cluster])))
            start = min(start, DAY_MINUTES - duration)
            habits.append(
                Habit(activity_id, weekday, start, duration, round(confidence, 3), len(weeks))
            )
    return habits


def _overlaps(start: int, end: int, busy: list[tuple[int, int]]) -> bool:
    return any(start < b_end and b_start < end for b_start, b_end in busy)


def _find_slot(start: int, duration: int, busy: list[tuple[int, int]]) -> int | None:
    """Horário livre mais próximo de `start`, deslocando até SHIFT_LIMIT_MIN."""
    for offset in range(0, SHIFT_LIMIT_MIN + 1, ROUND_TO_MIN):
        for candidate in (start + offset, start - offset) if offset else (start,):
            if 0 <= candidate and candidate + duration <= DAY_MINUTES:
                if not _overlaps(candidate, candidate + duration, busy):
                    return candidate
    return None


def suggest_week(
    history: Iterable[Entry],
    existing: Iterable[Entry],
    target_week: dt.date,
    active_activity_ids: set[int] | None = None,
    skip_before: dt.date | None = None,
) -> list[Suggestion]:
    """Sugestões para a semana `target_week`, respeitando o que já está nela.

    history: blocos passados (pode incluir qualquer período; a janela é aplicada aqui).
    existing: blocos já presentes na semana-alvo.
    skip_before: não sugere para dias anteriores a essa data (ex.: hoje).
    """
    target_week = week_start(target_week)
    habits = learn_habits(history, target_week)
    if active_activity_ids is not None:
        habits = [h for h in habits if h.activity_id in active_activity_ids]

    by_day: dict[dt.date, list[Entry]] = defaultdict(list)
    for e in existing:
        by_day[e.date].append(e)

    suggestions: list[Suggestion] = []
    for weekday in range(7):
        day = target_week + dt.timedelta(days=weekday)
        if skip_before and day < skip_before:
            continue
        day_entries = by_day.get(day, [])
        busy = [(e.start_min, e.end_min) for e in day_entries if e.status != "skipped"]

        day_habits = sorted(
            (h for h in habits if h.weekday == weekday),
            key=lambda h: (-h.confidence, h.start_min),
        )
        for h in day_habits:
            already = any(
                e.activity_id == h.activity_id
                and abs(e.start_min - h.start_min) <= DUPLICATE_TOLERANCE_MIN
                for e in day_entries
            )
            if already:
                continue
            slot = _find_slot(h.start_min, h.duration_min, busy)
            s = Suggestion(h.activity_id, day, h.start_min, h.duration_min, h.confidence, h.weeks_seen)
            if slot is None:
                s.conflict = True
            else:
                if slot != h.start_min:
                    s.shifted_from = h.start_min
                    s.start_min = slot
                busy.append((s.start_min, s.end_min))
            suggestions.append(s)

    suggestions.sort(key=lambda s: (s.date, s.start_min))
    return suggestions
