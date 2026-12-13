# Runbook Production

## Prérequis
Docker Compose, domaine HTTPS, secrets Vault

## Variables
```bash
JWT_SECRET=...
DATABASE_URL=postgresql://user:pass@db:5432/budget_app
MINIO_ACCESS_KEY=...
MINIO_SECRET_KEY=...
```

## Déploiement
```bash
# Dev
 docker compose up -d

# Prod avec frontend Nginx multi-stage
 docker compose --profile prod up -d --build

# Ops backup
 docker compose --profile ops up -d
```

## Images
* Backend : `docker.io/library/budget_app-backend:latest`
* Frontend prod : `docker.io/library/budget_app-frontend-prod:latest`
* Push Docker Hub via CI sur main

## Migrations
```bash
docker compose exec db psql -U postgres -d budget_app -f migrations/01_schema.sql
docker compose exec db psql -U postgres -d budget_app -f migrations/02_users.sql
```

## Backup
Cron quotidien `0 2 * * *` dans conteneur `backup`
* Dump SQL + custom `-Fc`
* Stockage : `./backups`
* Rétention : 7 jours automatique
```bash
docker compose exec backup sh /infra/backup.sh
```

## Monitoring
* Health: GET /health
* Logs : json-file max-size 10m max-file 3
* MinIO console: http://localhost:9001
* Prometheus: http://localhost:9090
* Grafana: http://localhost:3000

## Optimisations
* Build cache BuildKit pip/npm
* Multi-stage frontend Nginx
* Restart unless-stopped
* Healthchecks db/backend/frontend

## Rollback
```bash
docker compose down
docker compose up -d --build
```

## Sécurité
* Rotation JWT_SECRET trimestrielle
* Backup chiffré
* Accès RBAC vérifié
