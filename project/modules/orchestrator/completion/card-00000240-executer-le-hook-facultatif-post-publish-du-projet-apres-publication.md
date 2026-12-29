---
id: "CARD-00000240"
module: "orchestrator"
---

# CARD-00000240 — Exécuter le hook facultatif post_publish du projet après publication

- Dependencies: Aucune.

## Expected outcome

Chaque projet peut automatiser ses actions après publication et conserver ses personnalisations lors des mises à jour de KR. Vivacademy v2 pourrait ainsi livrer son banc à Studio sans modifier le kit.

## Scope and authorization

F autorise l’implémentation des cartes 240, 241 et 242 dans la même phase de release. La publication reste à autoriser. Un seul hook, sans moteur de plugins ni dépendance supplémentaire. Le projet fournit et maintient son script hors du kit, choisit les actions et leur ordre et garantit leur relance sans doublons. La migration de Vivacademy est hors périmètre.

Exemple de configuration dans `kanban-rememory.json`

```json
{
  "hooks": {
    "post_publish": ["node", "scripts/post-publish.mjs"]
  }
}
```

## Acceptance criteria

- Sans hook configuré, le comportement de KR reste inchangé.
- KR utilise la commande et le script de la révision approuvée. Une modification locale non approuvée de l’un ou de l’autre ne doit jamais être exécutée.
- Sur main comme en release, KR lance la commande une seule fois depuis la racine du checkout principal après confirmation de la publication sur origin/main, publication du tag, synchronisation de main, clôture et nettoyage de la phase. Une publication échouée ne déclenche rien.
- Le script reçoit dans son environnement `KR_SHA` (SHA complet du commit publié), `KR_VERSION` (version sans préfixe v, par exemple `0.99.0`) et `KR_CARDS` (tableau JSON des identifiants des cartes livrées, par exemple `["CARD-00000217","CARD-00000218"]`).
- Si la commande ne démarre pas ou renvoie un code non nul, KR indique explicitement que la publication a réussi et que le hook a échoué. La phase reste close et KR ne retente rien automatiquement.
- Le guide montre comment configurer le hook et relancer le script seul avec les mêmes valeurs, sans republier. Il précise que le script du projet doit éviter les doublons lors d’une relance.

## Execution and evidence

Tests en dépôts temporaires réussis sur main et en release. Le script reçoit le SHA publié, la version et les cartes depuis le dossier principal après nettoyage. Une publication refusée ne le lance pas. Une modification locale du script est refusée et un échec du hook laisse la phase publiée.

## History

- 2026-12-29T11:33:34+01:00 — Stage moved from `backlog` to `development`.

- 2026-12-29T11:40:05+01:00 — Stage moved from `development` to `completion`.

- 2026-12-29T11:40:05+01:00 — Merge approved for the verified candidate `2c419fbb7ca71665bc191a0b281c346f9ce749b9`: “Ok, je valide. Publie la phase 240 sur main.”.
