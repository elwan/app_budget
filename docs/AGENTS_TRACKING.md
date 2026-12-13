# Agents Tracking

## Backend Agent
- Tâches : FastAPI, JWT, RBAC, Redis rate limit, /ready, tests unitaires
- Statut : ✅ Implémenté, tests partiels
- Prochaine : corriger tests auth, ajouter fixtures DB

## Frontend Agent
- Tâches : React Vite, Tailwind, dark mode, Dashboard charts, Transactions filtres/date, PWA service worker
- Statut : ✅ Implémenté, tests E2E verts
- Prochaine : intégration UI rate limit headers

## Mobile Agent
- Tâches : Expo scaffold, bottom tabs, badges statut
- Statut : ✅ Scaffold + UI, à migrer vers React Navigation
- Prochaine : navigation officielle, tests device

## DevOps Agent
- Tâches : Docker Compose, CI, monitoring, backup, prod runbook
- Statut : ✅ Infra prête, tests E2E passent
- Prochaine : SSL/TLS, secrets vault

## QA Agent
- Tâches : Tests unitaires backend, E2E Playwright, intégration
- Statut : Tests unitaires en cours de correction, E2E verts
- Prochaine : couverture >80%, tests charge rate limit

## Intégration
- Backend ↔ Frontend : ✅ API JWT fonctionnelle
- Frontend ↔ MinIO : ✅ Upload documents
- Frontend ↔ Redis : ✅ Rate limit headers
- Mobile ↔ Backend : ✅ Auth + projets
