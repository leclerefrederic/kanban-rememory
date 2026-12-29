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
