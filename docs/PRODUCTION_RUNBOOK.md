# Production Runbook v1.2.1

## Déploiement local
```bash
docker compose -f docker-compose.prod.yml up -d
```

## Accès
- Frontend : https://budget.local
- API : https://api.budget.local/docs
- Traefik dashboard : http://localhost:8080

## TLS local
Certificats self-signed dans infra/certs/. Accepter l'avertissement navigateur.

## Backup / Restore
```bash
docker compose --profile ops up -d backup
```
Restore : copier dump Postgres et MinIO, redémarrer services.

## Monitoring
Prometheus http://localhost:9090
Grafana http://localhost:3000

## Tests
k6 run tests/k6/load_test_auth.js
pytest backend/tests --cov=backend
