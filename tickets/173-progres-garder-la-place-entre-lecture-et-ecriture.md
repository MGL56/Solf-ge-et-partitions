---
titre: Progrès : garder la place entre Lecture et Écriture, moyenne par clé
type: evolution
statut: fait
session: cac198cc-ee76-5da6-8569-b66824133676
fichiers: solfege/ui/screens/stats.py solfege/ui/widgets.py solfege/core/storage.py solfege/lang tests/test_core.py
maj: 2027-01-02 08:02
---

# 173 · Progrès : garder la place entre Lecture et Écriture, moyenne par clé

**Fait** · évolution · mis à jour le 2027-01-02 08:02

## Description

Discussion 33 de l'appli : l'écran Progrès remonte quand on passe d'Écriture à Lecture, et il manque un pourcentage moyen par clé.

- L'écran garde sa place quand on change de choix dans la maîtrise par note
- Un pourcentage moyen à côté de « Clé de sol » et de « Clé de fa »

## Journal

### 2027-01-02 08:02 · Note

Ticket d'abord numéroté 172, comme deux autres créés en même temps : renuméroté à la fusion. Code inchangé.

### 2027-01-02 07:56 · Fait

L'écran Progrès ne bouge plus entre Lecture et Écriture, et chaque clé affiche son pourcentage moyen.

- **Fait** : la page garde sa place, sans saut d'une image, même quand les confusions du dessous changent de hauteur
- **Fait** : « 78 % en moyenne » en face du nom de chaque clé, sur toutes les réponses de la période, traduit dans les cinq langues
- **Tests** : 1144 réussis ; position des boutons mesurée image par image sur quatre changements

### 2027-01-02 07:52 · Pris (session cac198cc)
