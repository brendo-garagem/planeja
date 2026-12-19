"""Abre o Planejá com um banco de demonstração (4 semanas de rotina fictícia).

Uso:  python3 scripts/demo.py
O banco fica em ~/.cache/planeja-demo.db e é recriado a cada execução;
seus dados reais (~/.local/share/planeja/planeja.db) não são tocados.
"""

from __future__ import annotations

import datetime as dt
import os
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from planeja.db import Database  # noqa: E402
from planeja.timeutil import week_start  # noqa: E402

DEMO_DB = Path(os.path.expanduser("~/.cache/planeja-demo.db"))

# (atividade, dias da semana, horário, duração, probabilidade de acontecer)
ROUTINE = [
    ("Exercício", (0, 2, 4), 7 * 60, 45, 0.9),
    ("Cozinhar", (0, 1, 2, 3, 4), 12 * 60, 60, 0.95),
    ("Cozinhar", (0, 1, 2, 3, 4), 19 * 60, 50, 0.8),
    ("Lavar banheiro", (2,), 20 * 60 + 30, 40, 0.9),
    ("Limpar a casa", (5,), 9 * 60, 90, 1.0),
    ("Mercado", (5,), 15 * 60, 60, 0.75),
    ("Lavar roupa", (6,), 10 * 60, 30, 0.9),
]


DEMO_COLORS = {
    "Exercício": "#e83f8b", "Cozinhar": "#f2542d", "Lavar banheiro": "#3b6cf6",
    "Limpar a casa": "#0f9d94", "Mercado": "#2fa84f", "Lavar roupa": "#9b5de5",
}


def fill(db: Database, today: dt.date, weeks: int = 5, seed: int = 7) -> None:
    """Rotina fictícia; 5 semanas para o algoritmo (que exige 1 mês) já ter o que aprender."""
    rnd = random.Random(seed)
    ids = {}
    for name, *_rest in ROUTINE:
        if name not in ids:
            found = db.find_activity(name)
            ids[name] = found.id if found else db.add_activity(name, _rest[2], DEMO_COLORS[name])
    this_week = week_start(today)
    for w in range(weeks, -1, -1):
        monday = this_week - dt.timedelta(weeks=w)
        for name, days, start, dur, prob in ROUTINE:
            for d in days:
                day = monday + dt.timedelta(days=d)
                if day >= today or rnd.random() > prob:
                    continue
                jitter = rnd.choice([-15, -10, 0, 0, 0, 10, 15, 20])
                status = "done" if rnd.random() < 0.85 else "skipped"
                db.add_entry(ids[name], day, start + jitter, dur + rnd.choice([0, 0, 5, -5]), status=status)


def main() -> int:
    DEMO_DB.parent.mkdir(parents=True, exist_ok=True)
    DEMO_DB.unlink(missing_ok=True)
    db = Database(DEMO_DB)
    fill(db, dt.date.today())
    db.close()

    from planeja.ui.app import PlanejaApp

    app = PlanejaApp(db_path=DEMO_DB)
    app.set_application_id("io.github.brendo_garagem.Planeja.Demo")
    return app.run([sys.argv[0]])


if __name__ == "__main__":
    sys.exit(main())
