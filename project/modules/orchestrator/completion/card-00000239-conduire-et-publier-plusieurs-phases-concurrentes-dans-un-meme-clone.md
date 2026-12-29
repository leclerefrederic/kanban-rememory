---
id: "CARD-00000239"
module: "orchestrator"
---

# CARD-00000239 — Conduire et publier plusieurs phases concurrentes dans un même clone

- Dependencies: Aucune. Prolonge CARD-00000234, CARD-00000235 et CARD-00000238.

## Expected outcome

Pendant que la phase A attend mon approbation, je peux rédiger une spec, la conserver au backlog ou la faire avancer dans une phase B du même clone. Je peux publier B avant A sans embarquer le travail en attente ni changer de branche dans le dossier de A.

## Scope and authorization

F autorise le développement en release. La publication reste à autoriser.

Chaque phase de release dispose de sa branche, de son worktree et d’un orchestrateur responsable. Elle regroupe les cartes d’un seul module. Plusieurs phases peuvent concerner le même module. Les worktrees de cartes restent utilisables au sein de chaque phase.

Le backlog reste accessible depuis main pendant les releases. Rédiger et enregistrer une spec au backlog ne démarre aucune phase et ne consomme aucune place de WIP. Le travail directement sur main conserve son fonctionnement actuel. Les garanties de publication indépendante visent les phases de release.

La limite workflow.wip_limit s’applique séparément à chaque phase. Chaque phase peut accueillir jusqu’à 5 cartes actives, cartes bloquées comprises, sans plafond cumulé par module.

Adapter les commandes kr, les contrôles, le workflow et le guide. La coordination se limite à un clone.

## Acceptance criteria

- Avec A en attente d’approbation, créer et committer une spec sur main puis démarrer B depuis cette spec laisse intacts la branche, les fichiers et le candidat de A. La spec peut aussi rester au backlog, même à capacité pleine.
- Depuis chaque dossier, kr show distingue les phases ouvertes, leur module, branche, chemin, cartes et état de vérification. Il indique la phase courante. Une commande qui exige une phase sans pouvoir l’identifier échoue sans écrire et indique où la lancer.
- Deux créations simultanées produisent des identifiants de carte distincts. Deux démarrages visant la même carte ne donnent qu’un propriétaire. Les copies d’une carte dans les autres branches ne permettent ni de la reprendre ni de la compter deux fois.
- Si A et B concernent le même module et comptent chacune quatre cartes actives, démarrer simultanément une carte distincte dans chaque phase réussit. kr show affiche 5/5 pour chacune. Chaque phase refuse une sixième carte active.
- Si deux cartes démarrent simultanément dans une même phase à 4/5, une seule est acceptée, même si une des quatre cartes est bloquée.
- Vérifier une carte, l’intégrer, modifier un candidat ou échouer à un contrôle dans B ne change pas les résultats de A. Chaque demande d’approbation identifie la phase et la révision vérifiée. L’accord donné pour A ne permet jamais de publier B.
- Si A et B tentent de publier ensemble, une seule publication avance à la fois. La seconde attend ou signale qu’il faut réessayer, sans écraser main ni réserver le même tag. Toute avance de main local ou distant doit être intégrée avant publication, y compris les specs du backlog.
- Publier B en premier livre uniquement ses changements et ses cartes en plus du contenu de main, avec son approbation, son entrée de journal, son tag et son éventuelle notification. Seuls les worktrees de B devenus inutiles et propres sont retirés. A reste accessible avec ses modifications locales.
- Après publication de B, A ne peut plus publier son ancien candidat. Intégrer le nouveau main, recalculer la version selon le bump de A, revérifier et obtenir un nouvel accord permet de publier A. Les deux livraisons restent présentes dans le journal, même le même jour, avec deux tags distincts.
- En cas de conflit à la synchronisation, seule la phase concernée reste en attente de résolution. Une interruption après la mise à jour de main permet de reprendre la clôture sans doubler la version, le journal ou une notification déjà confirmée.
- Une phase unique déjà ouverte reste récupérable. Les parcours existants sur main, en release simple et en release avec plusieurs worktrees de cartes restent utilisables.

## Execution and evidence

Tests dans test-kr.py avec plusieurs processus Git et un dépôt distant local. Les scénarios couvrent la réservation des cartes, les deux phases à 5/5, la concurrence à la publication, la reprise après mise à jour de main et la conservation des deux livraisons dans le journal.

## History

- F lance la carte 239 en release.

- F ramène la limite à 5 cartes actives par phase.
- F fixe la capacité à 10 cartes par phase, y compris pour plusieurs phases du même module.
- F demande de spécifier plusieurs phases concurrentes dans le même clone, avec approbation et publication propres à chacune, pour pouvoir rédiger des specs sans attendre.

- 2026-12-29T11:14:54+01:00 — Stage moved from `backlog` to `development`.

- 2026-12-29T11:21:34+01:00 — Stage moved from `development` to `completion`.

- 2026-12-29T11:21:34+01:00 — Merge approved for the verified candidate `1290ba818da7e2277eaaf2381ef616c32622d047`: “Ok, tu peux fusionner et publier la release 0.5.0.”.
