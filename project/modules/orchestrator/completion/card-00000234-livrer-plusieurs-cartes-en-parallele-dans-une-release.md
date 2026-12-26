---
id: "CARD-00000234"
module: "orchestrator"
---

# CARD-00000234 — Livrer plusieurs cartes en parallèle dans une release

- Dependencies: Aucune.

## Expected outcome

Livrer des cartes indépendantes d’un même module en une publication 0.3.0.

## Scope and authorization

F demande l’implémentation dans une release 0.3.0. Mode facultatif, worktrees locaux, intégration par l’orchestrateur, documentation et kit.

## Acceptance criteria

- Le mode séquentiel reste disponible et la limite WIP est respectée.
- Chaque agent vérifie sa révision dans son worktree sans modifier les registres centraux.
- L’orchestrateur intègre les révisions vérifiées une par une et voit leur état.
- La publication exige intégration ou annulation de chaque carte et vérification collective.

## Execution and evidence

Les essais dans des dépôts temporaires couvrent la publication commune de deux cartes, le refus d’une révision modifiée, la limite WIP, l’annulation et la résolution d’un conflit suivie d’une nouvelle vérification. Aucun workflow GitHub Actions dans ce dépôt. Aucun déploiement externe effectué.

## History

- 2026-12-26T08:46:59+01:00 — Stage moved from `backlog` to `development`.

- 2026-12-26T08:57:46+01:00 — Stage moved from `development` to `completion`.

- 2026-12-26T08:57:46+01:00 — Merge approved for the verified candidate `e86e4a88411f26adea82dde01ff2a083e7bfe085`: “Ok G, je valide. Fusionne sur main et publie la v0.3.0 avec notification Slack.”.
