---
id: "CARD-00000241"
module: "orchestrator"
---

# CARD-00000241 — Alléger la rédaction des cartes simples

- Dependencies: Aucune.

## Expected outcome

L’orchestrateur adapte le niveau de détail de chaque carte à la complexité du travail. Une demande simple peut tenir en quelques lignes tout en précisant le changement attendu et la façon de le vérifier.

## Scope and authorization

F autorise l’implémentation des cartes 240, 241 et 242 dans la même phase de release. La publication reste à autoriser. Adapter le workflow et le modèle de carte. Laisser le choix du niveau de détail à l’orchestrateur, sans option `--lite` ni classification de complexité.

## Acceptance criteria

- Les sections facultatives vides sont omises. Les dépendances sont indiquées uniquement lorsqu’elles existent.
- Le périmètre et le résultat attendu peuvent tenir dans un même paragraphe. Les critères de validation restent observables.
- Une ligne suffit pour consigner les vérifications si elle précise le contrôle effectué et son résultat.
- KR continue d’alimenter automatiquement l’historique. Le cycle de vie, les contrôles et les autorisations restent inchangés.
- Le workflow illustre le format court avec une carte simple comme celle ci-dessous. Le format détaillé reste utilisable.

```markdown
# CARD-NNNNNNNN — Corriger le libellé du bouton

Remplacer « Enregistrer » par « Sauvegarder » dans le formulaire utilisateur.

## Validation

- Le nouveau libellé apparaît sur ordinateur et mobile.

## History
```

## Execution and evidence

Modèle court et exemple ajoutés au workflow. La suite KR vérifie la création, les transitions et l’historique automatique avec le modèle court. Les cartes détaillées existantes passent la validation.

## History

- 2026-12-29T11:33:34+01:00 — Stage moved from `backlog` to `development`.

- 2026-12-29T11:40:05+01:00 — Stage moved from `development` to `completion`.

- 2026-12-29T11:40:05+01:00 — Merge approved for the verified candidate `2c419fbb7ca71665bc191a0b281c346f9ce749b9`: “Ok, je valide. Publie la phase 240 sur main.”.
