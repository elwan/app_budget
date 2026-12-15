# Budget App - Suivi Budgétaire Strict Franc près

Application web/mobile multi-utilisateurs, multi-devises USD/EUR/XOF, avec upload de factures/reçus.

## Organisation Digital Factory

**Agents minimum par spécialité**
1. Product / PM
2. Data Engineer / ETL
3. Backend Engineer
4. Frontend Web
5. Mobile Engineer
6. DevOps / QA / Sécurité

## Stack
Backend : FastAPI, PostgreSQL, Alembic, JWT
Frontend Web : React + Vite + TypeScript
Mobile : React Native / Expo
Infra : Docker Compose, MinIO, CI/CD GitHub Actions
Tests : pytest, Playwright, Jest, Detox

## Livrables
- Schéma PostgreSQL ACID avec contraintes
- ETL de migration des CSV historiques
- API REST + OpenAPI
- App Web + App Mobile
- Suite de tests automatisés
- Documentation & runbooks

## Démarrage Dev
```bash
cd budget_app
docker compose up -d
```

## Démarrage Prod
```bash
cd budget_app
docker compose -f docker-compose.prod.yml up -d
```

Accès : https://budget.local / https://api.budget.local

## Tests charge
```bash
TOKEN=$(curl -s -X POST http://localhost:8000/auth/login -H "Content-Type: application/json" -d '{"email":"test@example.com","password":"test123"}' | jq -r .access_token)
export TOKEN
k6 run tests/k6/load_test_auth.js
```

Voir docs/ROADMAP.md pour le suivi étape par étape.
