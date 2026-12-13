# Sécurité

## Auth
* JWT HS256, expiration 7 jours
* Mots de passe hashés pbkdf2_sha256 via passlib
* RBAC via project_members

## Upload
* Validation MIME
* Nom fichier sécurisé avec timestamp
* MinIO bucket isolé

## Production
* JWT_SECRET fort
* HTTPS obligatoire
* Rate limiting sur /auth
* Logs d’audit dans table audit_log

## Tests
* Unit tests pytest backend
* E2E Playwright
