---
id: "CARD-00000250"
module: "orchestrator"
---

# CARD-00000250 — Détecter les conflits de tags distants avant publication

F demande d’éviter une publication partielle en cas de conflit de tag.

## Validation

- Refuser un tag distant concurrent avant la clôture, sans avancer main.
- Publier main et le tag ensemble et conserver la reprise après interruption.

## Vérification

Un tag distant existant empêche la clôture. Un refus serveur du seul tag laisse main intacte, puis la reprise aboutit dans le dépôt de test.

## History

- 2026-12-29T12:44:22+01:00 — Stage moved from `backlog` to `development`.

- 2026-12-29T12:47:48+01:00 — Stage moved from `development` to `completion`.

- 2026-12-29T12:47:48+01:00 — Merge approved for the verified candidate `ff0b060d7855ad8d32fd5dc0ff46a74447340e96`: “Je valide la fusion et la publication de la v0.9.0.”.
