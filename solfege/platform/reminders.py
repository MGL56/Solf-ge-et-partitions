"""Rappels quotidiens/hebdomadaires.

Sur Android, la programmation est déléguée à ``ReminderReceiver`` (Java,
voir ``android_src/``) via pyjnius : l'AlarmManager réveille le receiver
même application fermée, et il se reprogramme seul (y compris après un
redémarrage du téléphone). Ailleurs (desktop), ces fonctions ne font rien.
"""
from __future__ import annotations

from datetime import date

from kivy.logger import Logger
from kivy.utils import platform

from ..core.i18n import tr
from ..core.planning import PracticePlan

IS_ANDROID = platform == "android"
RECEIVER = "org.solfege.pianonotes.ReminderReceiver"
PIECES = 1  # numéro du rappel des morceaux dans ReminderReceiver (0 : solfège)


def _context_and_receiver():
    from jnius import autoclass  # type: ignore

    activity = autoclass("org.kivy.android.PythonActivity").mActivity
    return activity, autoclass(RECEIVER)


def request_notification_permission():
    if not IS_ANDROID:
        return
    try:
        from android.permissions import request_permissions  # type: ignore

        request_permissions(["android.permission.POST_NOTIFICATIONS"])
    except Exception as exc:  # pragma: no cover - dépend de l'appareil
        Logger.warning(f"Rappels: permission notifications indisponible ({exc})")


def _apply(plan: PracticePlan, enabled: bool, texts: tuple, *slot) -> bool:
    if not IS_ANDROID:
        return False
    try:
        ctx, receiver = _context_and_receiver()
        receiver.configure(
            ctx,
            *slot,
            bool(enabled),
            int(plan.days_mask),
            int(plan.hour),
            int(plan.minute),
            int(plan.follow_up_delay_min if plan.follow_up else 0),
            *texts,
        )
        return True
    except Exception as exc:  # pragma: no cover
        Logger.error(f"Rappels: programmation impossible ({exc})")
        return False


def apply_plan(plan: PracticePlan) -> bool:
    """Programme (ou annule) les rappels de solfège. Retourne True si c'est effectif."""
    return _apply(plan, plan.enabled, (
        tr("C'est l'heure de votre séance de solfège"),
        tr("Objectif du jour : {n} min de lecture de notes.", n=plan.goal_minutes),
        tr("Séance pas encore faite"),
        tr("Il reste à faire vos {n} min aujourd'hui. On s'y met ?", n=plan.goal_minutes),
    ))


def apply_piece_plan(plan: PracticePlan) -> bool:
    """Programme (ou annule) les rappels des morceaux. Un APK d'avant ce planning ne connaît
    qu'un rappel : l'erreur est notée et celui du solfège continue."""
    return _apply(plan, plan.enabled and bool(plan.since), (
        tr("C'est l'heure de travailler votre morceau"),
        tr("Objectif du jour : {n} min au piano.", n=plan.goal_minutes),
        tr("Votre morceau vous attend"),
        tr("Il reste à faire vos {n} min au piano. On s'y met ?", n=plan.goal_minutes),
    ), PIECES)


def mark_goal_reached(day: date, pieces: bool = False):
    """Indique au receiver que l'objectif du jour est atteint (pas de rappel)."""
    if not IS_ANDROID:
        return
    try:
        ctx, receiver = _context_and_receiver()
        receiver.markGoalReached(ctx, *((PIECES,) if pieces else ()), int(day.strftime("%Y%m%d")))
    except Exception as exc:  # pragma: no cover
        Logger.error(f"Rappels: marquage impossible ({exc})")
