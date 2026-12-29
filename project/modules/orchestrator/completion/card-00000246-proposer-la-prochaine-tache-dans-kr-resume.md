---
id: "CARD-00000246"
module: "orchestrator"
---

# CARD-00000246 — Proposer la prochaine tâche dans kr resume

F demande une suggestion quand aucune phase locale n’est active.

## Validation

- Proposer la plus ancienne tâche disponible du backlog configuré sans la démarrer.
- Écarter les réservations et les cartes en attente, bloquées ou déjà prises. Signaler l’absence de candidat.

## Vérification

Tests réussis avec carte bloquée, backlog sans candidat et issue réservée.

## History

- 2026-12-29T12:39:31+01:00 — Stage moved from `backlog` to `development`.

- 2026-12-29T12:42:31+01:00 — Stage moved from `development` to `completion`.

- 2026-12-29T12:42:31+01:00 — Merge approved for the verified candidate `8d94fa22b235d966cf5130db986c5fc5e9a3ca54`: “Je valide la fusion et la publication de la v0.8.0.”.
