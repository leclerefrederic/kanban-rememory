---
id: "CARD-00000252"
module: "orchestrator"
---

# CARD-00000252 — Empêcher deux sessions de piloter la même phase sans transfert explicite

GitHub [#2](https://github.com/leclerefrederic/kanban-rememory/issues/2)

````markdown
> ## Incident observé avec KR 0.9.0

> Deux sessions Codex ont modifié simultanément les mêmes fichiers dans le même répertoire de travail. La première avait ouvert une phase avec `kr start --issue … --release`. La seconde a vu la phase active dans `kr show`, l’a reprise et a fini par committer les changements des deux sessions ensemble. GitHub ne montre qu’une réservation et KR une seule carte.

> Dans `orchestrator/tools/kanban/phase.py`, KR reconnaît le propriétaire par le chemin du répertoire de travail et vérifie la branche. Les deux sessions satisfont ces contrôles. Dans `worktrees.py`, le verrou sérialise les commandes KR. Il est libéré entre deux commandes. Le workflow demande de vérifier que la session précédente a cessé de travailler, mais ce contrôle reste manuel.

> ## Comportement attendu

> Une seule session à la fois peut piloter une phase. Identifier la session propriétaire dès l’ouverture et conserver cette attribution entre les commandes. Une autre session doit pouvoir consulter la phase et comprendre comment demander un transfert. Le simple fait de partager le dépôt, la branche ou le compte GitHub ne vaut jamais autorisation de reprise.

> ## Critères de validation

> - [ ] Reproduire le cas avec deux sessions A et B dans le même répertoire, sur la même branche. B voit la phase occupée dans `kr show`. Le workflow lui impose de s’arrêter avant toute modification des fichiers.
> - [ ] Sans transfert, KR bloque la reprise pour traitement et les commandes qui modifient, vérifient ou publient la phase depuis B. Une commande de consultation ne change jamais le propriétaire.
> - [ ] Un transfert explicite et tracé donne la main à B et retire immédiatement à A le droit de piloter la phase. Deux demandes simultanées ne peuvent pas aboutir toutes les deux.
> - [ ] Prévoir une récupération explicite avec confirmation de l’utilisateur si A a disparu, si la session est impossible à identifier ou si une phase existante n’a pas encore de propriétaire de session. Aucun transfert silencieux.
> - [ ] Conserver les phases indépendantes et la délégation autorisée de cartes dans des répertoires de travail distincts.
> - [ ] Couvrir ces cas par des tests et documenter la procédure de transfert. Préciser ce que KR peut bloquer directement et ce qui dépend du respect du workflow par les agents pour les écritures hors KR.

````

## Vérification

Les tests simulent deux sessions dans le même répertoire, deux transferts concurrents, la récupération après confirmation, des phases indépendantes et la vérification déléguée. La phase existante a été reprise avec l’accord de F.

## History

- 2026-12-30T15:22:18+01:00 — Stage moved from `backlog` to `development`.

- 2026-12-30T15:26:26+01:00 — Stage moved from `development` to `completion`.

- 2026-12-30T15:26:26+01:00 — Merge approved for the verified candidate `383681174a1513c2b5008fea4cf922fb10a08c20`: “Fais tout m'en branle”.
