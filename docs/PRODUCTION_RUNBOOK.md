# Production Runbook – Budget App

## Prérequis
- Docker + Docker Compose
- Variables d’environnement dans `.env.prod`

## Déploiement
```bash
cp .env.example .env.prod
# éditer JWT_SECRET, DB_PASSWORD, MINIO creds
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build
```

## Services
- Backend : `budget_app-backend` → http://localhost:8000
- Frontend prod : Nginx → http://localhost:8080
- DB : Postgres 16
- MinIO : 9000/9001
- Redis : 6379
- Prometheus : 9090
- Grafana : 3000

## Santé
```bash
curl http://localhost:8000/health
curl http://localhost:8000/ready
```

## Backup
```bash
docker compose --profile ops up -d backup
```
Backups dans `./backups` avec rétention 7 jours.

## Sécurité
- JWT_SECRET fort
- Rate limiting activé
- CORS restreint en prod
- Secrets via .env, jamais en code

## Mise à jour
```bash
git pull
docker compose up -d --build
```

## Monitoring
Grafana admin/admin, datasource Prometheus.
Métriques : `http_requests_total`, rate limit headers.

## Rollback
```bash
docker compose down
docker compose up -d $(docker compose ps -q)
```
