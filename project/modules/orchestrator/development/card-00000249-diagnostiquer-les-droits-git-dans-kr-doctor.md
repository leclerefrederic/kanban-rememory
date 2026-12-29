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
