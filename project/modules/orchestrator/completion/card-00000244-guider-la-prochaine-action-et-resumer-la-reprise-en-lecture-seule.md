---
id: "CARD-00000244"
module: "orchestrator"
---

# CARD-00000244 — Guider la prochaine action et résumer la reprise en lecture seule

F demande une release pour les deux premières priorités du retour Vivacademy V2. Dans la phase 219, KR proposait d’intégrer la carte 221 malgré des changements locaux. Suite de CARD-00000175.

## Validation

- `kr show` distingue l’attente de la phase et l’action possible par carte, y compris si le contrôle manque ou a expiré.
- `kr resume` indique branche, dossier, cartes, décisions, restrictions, contrôles, accords documentés et suite, sans déduire d’accord ni modifier les registres.
- Les divergences observables entre Git et les registres sont signalées.

## Vérification

Le test de régression a reproduit la suggestion d’intégration sur un dossier modifié, puis a réussi après correction. La reprise depuis une carte retrouve la restriction et la décision de la release sans changer son diff.

## History

- 2026-12-29T12:00:31+01:00 — Stage moved from `backlog` to `development`.

- 2026-12-29 — F demande une release pour les deux premières priorités.

- 2026-12-29T12:06:26+01:00 — Stage moved from `development` to `completion`.

- 2026-12-29T12:06:26+01:00 — Merge approved for the verified candidate `4e8a358608ab8dcb3736e3fccce1631362ef591b`: “alors oui. Mais on est passé en mode git et tu as créé une carte.”.
