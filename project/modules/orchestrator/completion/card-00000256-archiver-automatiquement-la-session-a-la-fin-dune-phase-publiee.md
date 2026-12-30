---
id: "CARD-00000256"
module: "orchestrator"
---

# CARD-00000256 — Archiver automatiquement la session à la fin d’une phase publiée

GitHub [#6](https://github.com/leclerefrederic/kanban-rememory/issues/6)

````markdown
> Après publication, retirer la session terminée de la liste des conversations actives.

> ## Critères de validation

> - Une fois la publication réussie, les éventuelles livraisons confirmées et la phase clôturée par KR, communiquer le bilan puis archiver uniquement la session propriétaire de la phase.
> - Garder la session ouverte en cas d’échec ou si une action reste en attente.
> - Si l’hôte ne permet pas l’archivage ou si celui-ci échoue, laisser la session ouverte et le signaler sans remettre en cause la publication.
````

## Vérification

Relecture du workflow et du guide pour les cas de réussite, d’échec, de livraison en attente et d’archivage indisponible. L’archivage réel attend la clôture de la phase.

## History

- 2026-12-31T00:42:00+01:00 — Stage moved from `backlog` to `development`.

- 2026-12-31T00:43:00+01:00 — Stage moved from `development` to `completion`.

- 2026-12-31T00:43:00+01:00 — Merge approved for the verified candidate `93690c8f20bc125bd7d525c45e47950b0b3056e1`: “Oui, publie la v0.9.5 et archive cette session.”.
