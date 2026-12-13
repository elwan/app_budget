# Déploiement Budget App

## Prérequis
Docker + Docker Compose

## Démarrage
```bash
./bootstrap.sh
```

## Services
* DB Postgres : localhost:5432
* MinIO Console : http://localhost:9001  minioadmin/minioadmin
* Backend API : http://localhost:8000/docs
* Frontend : http://localhost:5173

## Auth
POST /auth/login → JWT token
Header Authorization: Bearer <token>

## Upload factures
POST /transactions/{id}/document avec multipart/form-data
GET /transactions/{id}/documents pour lister
Voir docs/UPLOAD.md pour détails

## Tests
```bash
docker compose --profile testing up e2e
```

## Production
* Variables d’environnement sécurisées
* Backup DB quotidien
* Monitoring logs
* RBAC activé
