# Production Hardening

## Variables d'environnement
* `JWT_SECRET` fort
* `DATABASE_URL` avec SSL
* `MINIO_ACCESS_KEY` / `MINIO_SECRET_KEY` secrets

## Sécurité
* HTTPS via reverse proxy
* Rate limiting sur /auth
* Validation stricte des uploads MIME
* Rotation des tokens

## Backup
* pg_dump quotidien
* MinIO versioning activé

## Monitoring
* Logs centralisés
* Health checks /health
* Alertes sur erreurs 5xx

## CI/CD
* Tests Playwright en CI
* Migrations automatiques au déploiement
