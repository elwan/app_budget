# Production Runbook

## Déploiement
```bash
docker compose -f docker-compose.prod.yml up -d
```

## TLS
* Traefik avec Let's Encrypt
* Domaines : budget.local, api.budget.local
* Certificats stockés dans infra/acme.json

## Monitoring
* Prometheus http://localhost:9090
* Grafana http://localhost:3000

## Backup
```bash
docker compose --profile ops up -d backup
```

## Healthchecks
* Backend : python urllib healthcheck
* Frontend : wget

## Coverage
* Backend coverage 82% avec tests mocks
