"""Réglages communs aux exercices de notes (chrono, défilement, série, survie).

Ils se règlent une fois, depuis la liste des exercices, et valent pour tous. Le reste (clé,
étendue, durée, tempo, vies…) appartient à chaque exercice et reste dans ``config_<mode>``.
"""
from __future__ import annotations

from .exercise import EAR, MODES, NOTES, READ, SCROLL, WRITE, CONTENT_TITLES, ExerciseConfig
from .i18n import tr
from .keys import key_short_name

KEY = "config_common"
READING = ("content", "melodic", "reference", "key", "accidentals", "score_id", "score_order")
SHARED = ("page_size", "adaptive")  # lecture et écriture
OPTIONS = READING + SHARED


def _pick(config: dict) -> dict:
    """Réglages communs d'une configuration enregistrée, complétés par ceux du départ."""
    cfg = ExerciseConfig.from_dict(config)
    return {name: getattr(cfg, name) for name in OPTIONS}


def _from_exercises(storage) -> dict:
    """Première fois : réglages du dernier exercice lancé, chacun ayant alors les siens."""
    saved = {}
    for task, prefix in ((READ, "config_"), (WRITE, "config_write_")):
        for mode in MODES:
            stored = storage.get(prefix + mode)
            if stored:
                saved[task, mode] = stored
    if not saved:
        return _pick({})
    played = [(s["config"].get("task", READ), s["mode"])
              for s in reversed(storage.sessions_of(*MODES))
              if not s["config"].get("path") and not s["config"].get("goal")]
    order = [k for k in played if k in saved] + list(saved)
    options = _pick(saved[order[0]])
    if order[0][0] == WRITE:  # l'écriture n'a pas de réglages de lecture à elle
        reading = next((k for k in order if k[0] == READ), None)
        if reading:
            options.update({n: v for n, v in _pick(saved[reading]).items() if n in READING})
    return options


def load(storage) -> dict:
    stored = storage.get(KEY)
    if stored is not None:
        return _pick(stored)
    options = _from_exercises(storage)
    save(storage, options)
    return options


def save(storage, options: dict):
    storage.set(KEY, {name: options[name] for name in OPTIONS})


def apply(cfg: ExerciseConfig, options: dict) -> ExerciseConfig:
    """Donne à un exercice les réglages communs qui le concernent (l'écriture n'a ni armure, ni
    accords, ni partition)."""
    base = ExerciseConfig()
    for name in OPTIONS:
        used = cfg.task == READ or name in SHARED
        setattr(cfg, name, options[name] if used else getattr(base, name))
    return cfg


def changed(cfg: ExerciseConfig) -> list[str]:
    """Réglages communs qui ne sont plus ceux du départ, en quelques mots chacun.

    Rappelés avant l'exercice, pour qu'aucun ne reste actif à l'insu de l'utilisateur. Seuls
    comptent ceux qui agissent sur l'exercice choisi.
    """
    base = ExerciseConfig()
    out = []
    if cfg.task == READ and cfg.score_id:  # partition : ses notes et son armure à elle
        out.append(tr("D'une partition"))
    elif cfg.task == READ:
        if cfg.content != base.content:
            out.append(CONTENT_TITLES[cfg.content])
        if cfg.content == EAR and cfg.reference:
            out.append(tr("Note de référence"))
        if cfg.content == NOTES and cfg.melodic:
            out.append(tr("Groupes de notes"))
        if cfg.key:
            out.append(key_short_name(cfg.key).split(" · ")[0])
        if cfg.content in (NOTES, EAR) and cfg.accidentals:
            out.append(tr("Altérations"))
    if cfg.mode != SCROLL and cfg.page_size != base.page_size:
        out.append(tr("{page_size} notes par page", page_size=cfg.page_size))
    if cfg.adaptive and not cfg.score_id:
        out.append(tr("Points faibles"))
    return out
