# Budget App – Résumé consolidé

## Architecture
- **Backend**: FastAPI + PostgreSQL 16 + Redis + MinIO
- **Frontend**: React Vite + Tailwind + Recharts, dark mode
- **Mobile**: Scaffold Expo
- **Ops**: Docker Compose, Prometheus + Grafana, backup cron, CI GitHub Actions

## Services
- `db`: postgres:16
- `minio`: pgsty/minio:latest
- `redis`: redis:7-alpine
- `backend`: FastAPI, JWT, RBAC, rate limiting Redis, /ready, /metrics
- `frontend`: Vite dev, volume node_modules
- `frontend-prod`: Nginx multi-stage
- `e2e`: Playwright
- `prometheus`, `grafana`: monitoring
- `backup`: cron Docker-in-Docker

## Fonctionnalités clés
- Multi-utilisateurs, multi-projets, multi-devises XOF/USD/EUR
- ETL CSV 2018-2026
- Upload factures vers MinIO avec lien document
- Dashboard KPI + chart restant
- Transactions filtrables paginées export CSV
- Rate limiting IP 60/min, token 120/min avec headers
- RBAC via project_members

## Tests
- E2E Playwright passent
- CI build + push images Docker Hub

## Déploiement
```bash
docker compose up -d --build
# prod
docker compose --profile prod up -d
# monitoring
docker compose --profile monitoring up -d
```

## Accès
- Frontend: http://localhost:5173
- Backend docs: http://localhost:8000/docs
- Grafana: http://localhost:3000

## Prochaines étapes
- PWA offline
- Filtres avancés date/montant
- Mobile Expo complet
- Runbook production finalisé
