---
id: "CARD-00000236"
module: "orchestrator"
---

# CARD-00000236 — Régulariser le champ kit du dépôt source

- Dependencies: Aucune.

## Expected outcome

Éviter que la configuration du dépôt source indique une ancienne version installée de KR.

## Scope and authorization

F demande la régularisation du champ kit dans ce dépôt. Conserver les autres réglages et le fonctionnement des dépôts qui installent KR.

## Acceptance criteria

- La configuration ne présente plus la version 0.1.0 comme kit installé.
- La version de publication reste la référence pour construire les archives.
- Le Kanban et les autres réglages restent valides.

## Execution and evidence

Le champ facultatif kit désigne la version installée dans un dépôt utilisateur. Son retrait du dépôt source conserve la configuration effective chargée par KR. Le script de construction lit le champ version.

## History

- F choisit de travailler directement sur main.

- 2026-12-26T09:33:43+01:00 — Stage moved from `backlog` to `development`.

- 2026-12-26T09:34:18+01:00 — Stage moved from `development` to `completion`.

- 2026-12-26T09:34:18+01:00 — Merge approved for the verified candidate `5403d874db977a18515bedfbcb3c3c76c70dfbe9`: “Ok G, je valide le commit 5403d87. Tu peux publier la v0.3.2 avec notification Slack.”.
