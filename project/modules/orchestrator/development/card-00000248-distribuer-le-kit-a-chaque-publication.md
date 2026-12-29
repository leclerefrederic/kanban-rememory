---
id: "CARD-00000248"
module: "orchestrator"
---

# CARD-00000248 — Distribuer le kit à chaque publication

F demande la génération automatique du kit dans la release v0.9.0. Utiliser le hook post_publish du dépôt source.

## Validation

- Construire le ZIP depuis le commit publié et le joindre à la release GitHub du tag. Le README donne accès au dernier kit.
- Vérifier le ZIP et son installation sans publier pendant les tests.

## Vérification

ZIP contrôlé, installation dans un projet vierge réussie. Création de la release GitHub simulée avant approbation.

## History

- 2026-12-29T12:44:21+01:00 — Stage moved from `backlog` to `development`.
