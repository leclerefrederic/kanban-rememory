---
id: "CARD-00000242"
module: "orchestrator"
---

# CARD-00000242 — Utiliser GitHub Issues comme backlog et créer la carte à la prise en charge

- Dependencies: Aucune.

## Expected outcome

Plusieurs personnes ou agents peuvent proposer, rédiger, discuter et prioriser des spécifications dans GitHub Issues sans modifier main ni perturber les phases en cours. KR crée la carte uniquement lorsque le travail démarre.

## Scope and authorization

F autorise l’implémentation des cartes 240, 241 et 242 dans la même phase de release. La publication reste à autoriser. Ajouter un mode facultatif dans `kanban-rememory.json` avec `"backlog": "github"`. Conserver le mode `local` par défaut et la possibilité de démarrer directement une carte sans issue.

L’issue fait foi avant la prise en charge, puis la carte KR fait foi pour l’exécution. Aucune synchronisation bidirectionnelle automatique du périmètre.

## Acceptance criteria

- Avec `"backlog": "local"` ou sans ce paramètre, le fonctionnement actuel du backlog est préservé.
- En mode GitHub, créer ou modifier une issue, directement ou via un agent, ne crée aucune carte, ne consomme aucune place de travail en cours et ne modifie ni main ni les phases actives.
- Sur une demande comme « Traite l’issue #42 », KR respecte les règles habituelles de démarrage et de capacité. Il réserve l’issue et crée dans la phase de travail une carte contenant une copie des spécifications au démarrage et un lien vers l’issue d’origine.
- Si deux agents tentent simultanément de prendre la même issue, un seul obtient la réservation et crée la carte. L’autre est informé de la prise en charge existante.
- Modifier l’issue après le démarrage ne change pas la carte. Toute évolution du périmètre doit être explicitement intégrée à la carte avant exécution.
- Après publication vérifiée, KR clôt l’issue liée en indiquant la version livrée. Une publication échouée ne clôt pas l’issue.
- Même en mode GitHub, une carte sans issue peut démarrer et suivre le cycle habituel jusqu’à la publication.

## Execution and evidence

Tests avec GitHub simulé. Deux dépôts concurrents ont tenté de réserver la même issue, un seul a créé la carte. Vérification du contenu figé, de la capacité, de la clôture avec version après publication et du démarrage sans issue. Aucun appel sur une issue réelle.

## History

- 2026-12-29T11:33:34+01:00 — Stage moved from `backlog` to `development`.

- 2026-12-29T11:40:05+01:00 — Stage moved from `development` to `completion`.

- 2026-12-29T11:40:05+01:00 — Merge approved for the verified candidate `2c419fbb7ca71665bc191a0b281c346f9ce749b9`: “Ok, je valide. Publie la phase 240 sur main.”.
