# Changelog

## v1.0.0 - 2026-12-13
### Ajouté
- Production frontend multi-stage Nginx sur profil prod
- Build cache BuildKit pip/npm
- Logging json-file avec rotation 10m/3
- Restart unless-stopped sur tous les services critiques
- CI build-and-push Docker Hub avec cache GitHub Actions
- Rétention backup 7 jours automatique
- docker-compose.prod.yml et runbook mis à jour

## v0.9.0 - 2026-12-11
### Ajouté
- Service backup cron avec docker-compose profile ops

## v0.8.0 - 2026-12-11
### Ajouté
- Script backup automatique infra/backup.sh avec pg_dump quotidien

## v0.7.0 - 2026-12-11
### Ajouté
- Dashboard Grafana JSON de base pour http_requests_total

## v0.6.0 - 2026-12-11
### Ajouté
- Stack monitoring Prometheus + Grafana via docker-compose profiles
- prometheus.yml pour scraper /metrics backend

## v0.5.0 - 2026-12-11
### Ajouté
- Endpoint /metrics Prometheus avec compteur http_requests_total
- Monitoring prêt pour Grafana

## v0.4.0 - 2026-12-11
### Ajouté
- Persistance token mobile via AsyncStorage
- Cache offline de session

## v0.3.0 - 2026-12-11
### Ajouté
- Endpoint GET /transactions avec RBAC
- Mobile Projects écran affiche projets + transactions récentes

## v0.2.0 - 2026-12-11
### Ajouté
- Auth complète : register/login avec pbkdf2_sha256, endpoint /me
- RBAC project_members, auto-join projet à l’inscription
- Upload facture : POST /transactions/{id}/document avec MinIO, GET /transactions/{id}/documents
- Frontend React : dashboard, liste projets, upload UI + liste documents
- Mobile Expo scaffold avec écrans Projets et Upload
- Tests E2E Playwright pré-buildés, CI GitHub Actions
- Docs : UPLOAD, MOBILE, SECURITY, PRODUCTION_RUNBOOK, E2E_RUNBOOK

### Corrigé
- Vite allowedHosts pour tests Docker
- Playwright baseURL réseau service
- Passlib bcrypt → pbkdf2_sha256 pour compatibilité

### Amélioré
- Bootstrap applique toutes les migrations
- Seed utilisateur test pour E2E
