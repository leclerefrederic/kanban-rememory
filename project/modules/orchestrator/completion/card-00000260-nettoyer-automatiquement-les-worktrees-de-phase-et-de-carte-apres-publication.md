---
id: "CARD-00000260"
module: "orchestrator"
---

# CARD-00000260 — Nettoyer automatiquement les worktrees de phase et de carte après publication

GitHub [#10](https://github.com/leclerefrederic/kanban-rememory/issues/10)

````markdown
> ## Constat

> En usage multiphase, environ 7 Go de worktrees se sont accumulés. Le ménage a déjà été fait manuellement. La cause exacte de cette accumulation reste inconnue.

> Dans KR 0.9.2, le contrôle des fichiers ignorés dans kanban/phase.py peut conserver un worktree de phase en HEAD détachée après publication, par exemple si node_modules existe.

> ## Critères de validation

> - Après publication réussie, retirer les worktrees KR de la phase publiée et de ses cartes intégrées lorsque seuls des artefacts régénérables explicitement identifiés empêchent le nettoyage.
> - Préserver le checkout principal, les autres phases, les modifications locales, les révisions non intégrées et les fichiers ignorés de nature inconnue ou sensibles. Ne jamais forcer la suppression.
> - Pour chaque worktree conservé, indiquer son chemin, le motif et la taille sur disque.
> - Vérifier le comportement avec deux phases parallèles, des dépendances générées, un fichier local à préserver et un échec de publication. En cas d’échec, conserver les worktrees.

> Le périmètre concerne les prochaines publications. Aucun nettoyage rétroactif demandé.
````

## Vérification

Les trois tests ciblés passent. Deux phases concurrentes conservent les dépendances de la phase en échec. La phase publiée est retirée. Une sauvegarde ignorée, une modification locale ou une clé privée dans une carte empêchent le retrait du dossier concerné. Le diagnostic indique le chemin, le motif et la taille.

## History

- F demande de basculer les alertes KR du dépôt de Slack vers Telegram avant publication.

- F autorise la release dédiée, la réservation GitHub de #10 et les notifications Slack. Aucun nettoyage rétroactif.

- 2027-01-01T12:37:46+01:00 — Stage moved from `backlog` to `development`.

- 2027-01-01T12:51:41+01:00 — Stage moved from `development` to `completion`.

- 2027-01-01T12:51:41+01:00 — Merge approved for the verified candidate `e3089a9bad94ae4b6ece9483bd730b7c66b77582`: “OK G, je valide la révision e3089a9. Vas-y pour la publication de la v0.10.0.”.
