---
id: "CARD-00000237"
module: "orchestrator"
---

# CARD-00000237 — Contrôler une carte depuis le dossier de phase dans son propre worktree

Demande de F après une phase à plusieurs cartes. Autorisation de lancer la carte dans KR. Aucune dépendance.

- Permettre de cibler dès la première carte un worktree enregistré depuis le dossier de phase.
- Exécuter les contrôles dans le dossier ciblé et ne vérifier que son SHA, même si les autres cartes sont en cours.
- Refuser une cible absente ou déjà intégrée sans basculer sur la phase.
- Conserver le contrôle collectif obligatoire avant publication. Documenter et tester le parcours.

## History

- 2026-12-27T16:30:09+01:00 — Stage moved from `backlog` to `development`.

- 2026-12-27T16:36:42+01:00 — Stage moved from `development` to `completion`.

- 2026-12-27T16:36:42+01:00 — Merge approved for the verified candidate `99f49d292c56052fe0c54fcd5bae205ff55a6c68`: “passe la phase en cours”.
