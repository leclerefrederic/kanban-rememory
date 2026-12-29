---
id: "CARD-00000249"
module: "orchestrator"
---

# CARD-00000249 — Diagnostiquer les droits Git dans kr doctor

F demande de détecter les refus d’accès Git avant publication.

## Validation

- Tester le canal Git utilisé pour pousser sans modifier le dépôt distant. Un refus produit un diagnostic et un code non nul.
- Distinguer ce contrôle des règles serveur vérifiables seulement lors du push.

## Vérification

Simulation refusée avec le compte Git par défaut et réussie avec le compte propriétaire, sans modifier la configuration.

## History

- 2026-12-29T12:44:22+01:00 — Stage moved from `backlog` to `development`.

- 2026-12-29T12:47:48+01:00 — Stage moved from `development` to `completion`.

- 2026-12-29T12:47:48+01:00 — Merge approved for the verified candidate `ff0b060d7855ad8d32fd5dc0ff46a74447340e96`: “Je valide la fusion et la publication de la v0.9.0.”.
