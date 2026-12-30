---
id: "CARD-00000255"
module: "orchestrator"
---

# CARD-00000255 — Afficher les numéros des issues ou des cartes dans le titre de la session

GitHub [#5](https://github.com/leclerefrederic/kanban-rememory/issues/5)

````markdown
> Suite de #4 pour KR v0.9.4. Permettre de repérer depuis la liste des sessions quelle phase traite une issue ou une carte.

> ## Critères de validation

> - Dès l’ouverture de la phase, si l’hôte permet le renommage, afficher le numéro de phase suivi du premier numéro préfixé par #.
> - Avec un backlog GitHub, utiliser les numéros des issues, par exemple `Phase 325 #96 #97 #98`.
> - Avec un backlog local, utiliser les numéros des cartes KR sans préfixe CARD- ni zéros de remplissage, par exemple `Phase 325 #325 #326 #327`.
> - Après chaque ajout réussi, actualiser le titre en conservant le numéro de phase initial et les numéros précédents dans leur ordre d’ajout.
> - Si le renommage est indisponible, poursuivre la phase.
````

## Vérification

Codex a confirmé « Phase 255 #5 » à l’ouverture sur main. Relecture des exemples pour les deux modes et de la règle d’ajout via `kr start` ou `kr worktree`.

## History

- 2026-12-31T00:39:49+01:00 — Stage moved from `backlog` to `development`.

- 2026-12-31T00:40:33+01:00 — Stage moved from `development` to `completion`.

- 2026-12-31T00:40:33+01:00 — Merge approved for the verified candidate `4138d18e5a41f6b47a05aac44c62de9ed165ae27`: “Oui, publie la v0.9.4”.
