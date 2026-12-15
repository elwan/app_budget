# Agents Parallèles - Suivi d'intégration

## Agent DevOps
- Tâche: Healthcheck backend, TLS, secrets
- Statut: En cours - healthcheck corrigé, traefik.yml créé
- Dépendances: Backend, Docker Compose
- Livrables: docker-compose.prod.yml sécurisé, Traefik config

## Agent QA
- Tâche: Couverture tests >80%, tests charge rate limit
- Statut: En cours - test_rate_limit.py ajouté, test_coverage.py ajouté
- Dépendances: Backend, Redis
- Livrables: rapport coverage, script k6

## Agent Mobile
- Tâche: Cache offline, écrans supplémentaires
- Statut: En cours - Details.tsx créé, offline flag ajouté
- Dépendances: Backend API
- Livrables: App.tsx avec offline, screens/Details

## Intégrations à surveiller
- Backend API ↔ Frontend rate limit headers
- Backend API ↔ Mobile auth token
- MinIO ↔ Backend upload
- Redis ↔ Rate limiting
