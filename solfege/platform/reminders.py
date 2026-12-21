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

from ..core.planning import PracticePlan

IS_ANDROID = platform == "android"
RECEIVER = "org.solfege.pianonotes.ReminderReceiver"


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


def apply_plan(plan: PracticePlan) -> bool:
    """Programme (ou annule) les rappels. Retourne True si c'est effectif."""
    if not IS_ANDROID:
        return False
    try:
        ctx, receiver = _context_and_receiver()
        receiver.configure(
            ctx,
            bool(plan.enabled),
            int(plan.days_mask),
            int(plan.hour),
            int(plan.minute),
            int(plan.follow_up_delay_min if plan.follow_up else 0),
            "C'est l'heure de votre séance de solfège",
            f"Objectif du jour : {plan.goal_minutes} min de lecture de notes.",
            "Séance pas encore faite",
            f"Il reste à faire vos {plan.goal_minutes} min aujourd'hui. On s'y met ?",
        )
        return True
    except Exception as exc:  # pragma: no cover
        Logger.error(f"Rappels: programmation impossible ({exc})")
        return False


def mark_goal_reached(day: date):
    """Indique au receiver que l'objectif du jour est atteint (pas de rappel)."""
    if not IS_ANDROID:
        return
    try:
        ctx, receiver = _context_and_receiver()
        receiver.markGoalReached(ctx, int(day.strftime("%Y%m%d")))
    except Exception as exc:  # pragma: no cover
        Logger.error(f"Rappels: marquage impossible ({exc})")
