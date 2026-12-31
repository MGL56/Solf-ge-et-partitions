"""Planning de pratique : jours prévus, heure du rappel, objectif, assiduité.

Il y a deux plannings : le solfège, et les morceaux si la personne en crée un. Tant que le second
n'existe pas, tout le temps de pratique compte pour le premier.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timedelta
from typing import Mapping, Optional

from .i18n import Table, tr

DAY_NAMES = Table(enumerate(("Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi",
                             "Dimanche")))

DONE, MISSED, PENDING, REST, EXTRA, PARTIAL = "done", "missed", "pending", "rest", "extra", "partial"



def day_letters() -> list[str]:
    """Initiales des jours, du lundi au dimanche."""
    return tr("L M M J V S D").split()


@dataclass
class PracticePlan:
    enabled: bool = False
    days: list[bool] = field(default_factory=lambda: [True] * 5 + [False] * 2)  # lundi → dimanche
    hour: int = 18
    minute: int = 30
    goal_minutes: int = 10
    follow_up: bool = True  # relance si la séance n'est pas faite
    follow_up_delay_min: int = 120
    since: str = ""  # planning des morceaux : jour de sa création, vide s'il n'existe pas

    @classmethod
    def for_pieces(cls, today: date) -> "PracticePlan":
        """Planning des morceaux proposé au départ : surtout les jours sans solfège."""
        return cls(enabled=True, days=[i in (2, 5, 6) for i in range(7)], hour=19, minute=0,
                   goal_minutes=15, since=today.isoformat())

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Optional[dict]) -> "PracticePlan":
        if not data:
            return cls()
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})

    @property
    def days_mask(self) -> int:
        """Bit 0 = lundi … bit 6 = dimanche (format lu par le code Android)."""
        return sum(1 << i for i, on in enumerate(self.days) if on)

    def is_planned(self, day: date) -> bool:
        return self.days[day.weekday()] and day.isoformat() >= self.since

    def next_reminder(self, now: datetime) -> Optional[datetime]:
        if not self.enabled or not any(self.days):
            return None
        for offset in range(8):
            day = now.date() + timedelta(days=offset)
            if not self.is_planned(day):
                continue
            at = datetime.combine(day, datetime.min.time()).replace(hour=self.hour, minute=self.minute)
            if at > now:
                return at
        return None


def day_status(plan: PracticePlan, minutes: Mapping[str, float], day: date, today: date) -> str:
    done = minutes.get(day.isoformat(), 0.0)
    planned = plan.is_planned(day)
    if done >= plan.goal_minutes:
        return DONE if planned else EXTRA
    if day > today:
        return PENDING if planned else REST
    if not planned:
        return EXTRA if done > 0 else REST
    if day == today:
        return PARTIAL if done > 0 else PENDING
    return PARTIAL if done > 0 else MISSED


def week_statuses(plan: PracticePlan, minutes: Mapping[str, float], today: date) -> list[str]:
    """État des sept jours de la semaine. Les jours d'avant la première séance ne comptent pas
    comme manqués : l'appli n'était peut-être pas encore installée."""
    monday = today - timedelta(days=today.weekday())
    first = plan.since or min(minutes, default=today.isoformat())
    out = []
    for i in range(7):
        day = monday + timedelta(days=i)
        status = day_status(plan, minutes, day, today)
        out.append(REST if status == MISSED and day.isoformat() < first else status)
    return out


def solfege_minutes(minutes: Mapping[str, float], pieces: Mapping[str, float],
                    since: str) -> dict[str, float]:
    """Minutes par jour qui comptent pour le solfège : le temps passé sur les morceaux en est
    retiré depuis la création de leur planning. Les jours d'avant ne changent pas."""
    if not since:
        return dict(minutes)
    out = {day: m - pieces.get(day, 0.0) if day >= since else m for day, m in minutes.items()}
    return {day: m for day, m in out.items() if m > 1e-6}


def week_halves(plan: PracticePlan, piece_plan: PracticePlan, minutes: Mapping[str, float],
                pieces: Mapping[str, float], today: date) -> list[tuple[str, str]]:
    """États (solfège, piano) des sept jours de la semaine. ``minutes`` : tout le temps de
    pratique, dont ``pieces`` sur les morceaux.

    Sans planning des morceaux, ou avant sa création, les deux partagent l'objectif du solfège :
    l'état du jour revient alors à ce qui a été travaillé."""
    since = piece_plan.since
    solfege = week_statuses(plan, solfege_minutes(minutes, pieces, since), today)
    piano = week_statuses(piece_plan, pieces, today) if since else [REST] * 7
    monday = today - timedelta(days=today.weekday())
    out = []
    for i, halves in enumerate(zip(solfege, piano)):
        day = (monday + timedelta(days=i)).isoformat()
        if not since or day < since:
            played = pieces.get(day, 0.0)
            read = minutes.get(day, 0.0) - played > 1e-6
            halves = (solfege[i] if read or not played else REST, solfege[i] if played else REST)
        out.append(halves)
    return out


def streak(plan: PracticePlan, minutes: Mapping[str, float], today: date) -> int:
    """Nombre de jours prévus consécutifs où l'objectif a été atteint.

    Les jours de repos ne cassent pas la série, aujourd'hui non plus tant
    qu'il n'est pas terminé.
    """
    if not any(plan.days):
        return 0
    count = 0
    day = today
    for _ in range(3660):
        status = day_status(plan, minutes, day, today)
        if status == DONE:
            count += 1
        elif status in (MISSED, PARTIAL) and day != today:
            break
        day -= timedelta(days=1)
        if day.isoformat() < min(minutes, default=today.isoformat()):
            break
    return count


def compliance(
    plan: PracticePlan, minutes: Mapping[str, float], today: date, weeks: int = 4
) -> Optional[float]:
    """Part des jours prévus (passés, aujourd'hui inclus s'il est fait) respectés."""
    planned = done = 0
    for offset in range(weeks * 7):
        day = today - timedelta(days=offset)
        if not plan.is_planned(day):
            continue
        status = day_status(plan, minutes, day, today)
        if day == today and status != DONE:
            continue
        planned += 1
        done += status == DONE
    return done / planned if planned else None
