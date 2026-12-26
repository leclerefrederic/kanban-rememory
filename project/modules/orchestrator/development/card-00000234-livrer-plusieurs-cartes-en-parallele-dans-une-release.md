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

## History

- 2026-12-26T08:46:59+01:00 — Stage moved from `backlog` to `development`.
