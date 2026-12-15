# Changelog

## v1.2.1 - 2026-12-15
### Ajouts
- TLS self-signed avec Traefik provider file
- Frontend Vite allowed hosts pour budget.local / api.budget.local
- Infra dynamic.yml + certificats self-signed
- ETL prod chargé : 40 projets, 57 transactions
- PWA offline, mobile React Navigation, rate-limit Redis persistant

### Modifications
- docker-compose.prod.yml : Traefik file provider, backend/frontend sans labels Docker
- Vite config allowedHosts étendu

### Corrections
- Host bloqué Vite résolu
- Traefik 404 résolu via provider file

### Sécurité
- Rate-limit IP 60/min, token 120/min avec headers
- JWT + RBAC opérationnels
