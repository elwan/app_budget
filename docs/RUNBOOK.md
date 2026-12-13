# Runbook Livraison Budget App

## Checklist Tests
- [ ] Backend tests pytest >90% coverage
- [ ] API contract OpenAPI valide
- [ ] ETL migration CSV sans perte, rollback testé
- [ ] Frontend E2E Playwright dashboard
- [ ] Mobile Detox smoke tests
- [ ] Sécurité JWT + RBAC
- [ ] Audit log fonctionnel

## Procédure Déploiement
1. docker compose up -d
2. Appliquer migrations
3. Lancer ETL
4. Lancer tests CI
5. Déployer staging
6. Revue agents
7. Déployer production

## Critères Acceptation
* Suivi franc près XOF
* Multi-devises USD/EUR/XOF avec taux historique
* Multi-utilisateurs multi-projets
* Upload factures/reçus
* Reporting solde/restant/déficit

## Suivi Erreurs
Tout incident bloquant → rollback ACID + audit_log + revue post-mortem.
