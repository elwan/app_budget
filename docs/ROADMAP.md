# Roadmap & Suivi Strict

## Phase 1 - Discovery & Modélisation
- [x] Analyse qualité données CSV
- [x] Schéma PostgreSQL ACID
- [x] Mapping colonne à colonne
- [ ] Validation mapping avec utilisateur

## Phase 2 - Data & ETL
- [ ] Script ETL Python pandas/psycopg2
- [ ] Tests d'intégrité ACID, rollback
- [ ] Migration des CSV historiques
- [ ] Tests de non-régression données

## Phase 3 - Backend API
- [ ] FastAPI scaffold
- [ ] Auth JWT + RBAC par projet
- [ ] Endpoints Projects, Transactions, Budgets, Payments, Documents
- [ ] Tests pytest >90% coverage

## Phase 4 - Frontend Web
- [ ] React Vite scaffold
- [ ] Dashboard solde/restant/déficit
- [ ] Upload factures
- [ ] Tests Playwright E2E

## Phase 5 - Mobile
- [ ] Expo React Native scaffold
- [ ] Screens principales
- [ ] Tests Detox

## Phase 6 - DevOps & QA
- [ ] Docker Compose
- [ ] CI/CD GitHub Actions
- [ ] Tests automatisés + rapport
- [ ] Audit sécurité

## Gouvernance
Chaque phase = Definition of Done + Checklist tests + Revue agent.
