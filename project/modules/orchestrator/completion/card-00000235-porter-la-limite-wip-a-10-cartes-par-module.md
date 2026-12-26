---
id: "CARD-00000235"
module: "orchestrator"
---

# CARD-00000235 — Porter la limite WIP à 10 cartes par module

- Dependencies: Aucune.

## Expected outcome

Autoriser jusqu’à dix cartes actives par module dans le dépôt source de KR.

## Scope and authorization

F demande une limite de 10 directement sur main. Modifier le réglage du dépôt et isoler la limite du scénario de test séquentiel. Conserver les réglages de l’installateur.

## Acceptance criteria

- Le tableau indique une capacité de 10 par module.
- La dixième carte active est acceptée et la onzième refusée.
- Le test séquentiel conserve sa limite explicite de 1.

## Execution and evidence

Le tableau affiche une capacité de 10 pour les trois modules. Avec le workflow du dépôt, un essai dans un dépôt temporaire accepte dix cartes actives et refuse la onzième.

## History

- 2026-12-26T09:30:50+01:00 — Stage moved from `backlog` to `development`.

- 2026-12-26T09:32:04+01:00 — Stage moved from `development` to `completion`.

- 2026-12-26T09:32:04+01:00 — Merge approved for the verified candidate `a132b280bdfaf2f60eef9fb0678db671c3a915ff`: “Ok G, je valide le commit a132b28. Tu peux publier la v0.3.1 avec notification Slack.”.
