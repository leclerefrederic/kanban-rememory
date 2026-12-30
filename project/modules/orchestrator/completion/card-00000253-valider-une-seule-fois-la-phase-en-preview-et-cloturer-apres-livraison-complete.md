---
id: "CARD-00000253"
module: "orchestrator"
---

# CARD-00000253 — Valider une seule fois la phase en Preview et clôturer après livraison complète

GitHub [#3](https://github.com/leclerefrederic/kanban-rememory/issues/3)

````markdown
> F souhaite qu’une seule décision humaine couvre une phase. La validation de la Preview de la révision vérifiée autorise la publication et la mise en production sur toutes les cibles annoncées, y compris Studio quand il est prévu.

> ## Validation

> - Réutiliser cet accord pour la même révision et les mêmes cibles, y compris après interruption. Un changement de révision ou de périmètre exige un nouvel accord.
> - Attendre la livraison effective de toutes les cibles avant de finaliser la phase, les cartes et les issues livrées et de libérer les réservations.
> - En cas d’échec, indiquer le blocage concret et permettre la reprise sans nouvelle validation humaine ni répétition des opérations déjà réussies.
> - Garder les règles de déploiement spécifiques dans chaque projet. Ne pas étendre rétroactivement les accords des anciennes versions.

````

## History

- 2026-12-30T15:31:37+01:00 — Stage moved from `backlog` to `development`.

- 2026-12-30 — F demande de poursuivre sur main et autorise la publication jusqu’à la clôture de l’issue #3.

- 2026-12-30T15:37:53+01:00 — Stage moved from `development` to `completion`.

- 2026-12-30T15:37:53+01:00 — Merge approved for the verified candidate `292982a5ec02499a484564643dab98e63f62d89b`: “tu as mon accord pur tout pousser jusqu'à cloture de l'issue 3.”.
