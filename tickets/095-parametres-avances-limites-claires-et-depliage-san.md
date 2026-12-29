---
titre: Paramètres avancés : limites claires et dépliage sans saut
type: bug
statut: fait
session: 0c8bab37-d546-505b-8233-a617fec16a7c
fichiers: solfege/ui/widgets.py solfege/ui/screens/setup.py solfege/ui/screens/stats.py
maj: 2026-12-29 17:33
---

# 095 · Paramètres avancés : limites claires et dépliage sans saut

**Fait** · bug · mis à jour le 2026-12-29 17:33

## Description

On ne voit pas où commencent et finissent les « Paramètres avancés », et l'écran réagit bizarrement quand on touche la ligne.

- **En refermant** : la page saute, puis glisse toute seule
- **En ouvrant** : dans « Notes qui défilent », les options s'ouvrent sous le bord de l'écran
- **Même ligne** : « Historique des séances » dans Progrès, à garder cohérente

## Journal

### 2026-12-29 17:33 · Fait

Les « Paramètres avancés » forment un cadre teinté, et la page glisse sans sauter quand on les ouvre ou les referme.

- **Limites** : un seul cadre, du titre au bouton « Replier » tout en bas
- **Dépliage** : la page monte pour montrer les options, puis revient à sa place ; seule la partie dépliée change
- **Historique des séances** : même composant (FoldPanel) dans Progrès
- **Armure** : le texte rétrécit au lieu de toucher − et + sur écran étroit
- **Tests** : 468 réussis, 6 ignorés ; appuis simulés image par image ; vu en clair, en sombre et sur écran étroit

### 2026-12-29 17:30 · Pris (session 0c8bab37)
