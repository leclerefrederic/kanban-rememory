---
id: "CARD-00000258"
module: "orchestrator"
---

# CARD-00000258 — Consigner la consommation de tokens par carte

GitHub [#8](https://github.com/leclerefrederic/kanban-rememory/issues/8)

````markdown
> Mesurer automatiquement la consommation Codex et Claude Code par carte, en conservant les totaux de phase dans le journal. Développement demandé sur main.

> ## Validation

> - Relever les compteurs par session au démarrage et aux changements de carte, puis consolider à la publication.
> - Distinguer entrée, cache et sortie par hôte, sans double comptage. Garder les opérations communes ou ambiguës au niveau phase.
> - Expliquer les mesures indisponibles selon les indices disponibles, sans inventer de consommation.
> - Vérifier les phases avec une et plusieurs cartes. Conserver les anciens journaux intacts.
````

## History

- 2026-12-31T01:47:27+01:00 — Stage moved from `backlog` to `development`.

- 2026-12-31T01:52:29+01:00 — Stage moved from `development` to `completion`.

- 2026-12-31T01:52:29+01:00 — Merge approved for the verified candidate `068f3fe30123d9ea36988a6d30747f4246b93dc8`: “Oui, déploie la v0.9.7 et n’archive pas ce chat.”.
