# Runbook E2E Upload

## Lancer les tests
```bash
docker compose --profile testing up e2e
# ou
cd tests/e2e && npx playwright test
```

## Scénarios
* Frontend upload facture flow : sélection transaction, upload fichier, vérification apparition lien
* API upload with JWT : login, POST /transactions/{id}/document, GET /transactions/{id}/documents

## Prérequis
* Backend up sur http://localhost:8000
* Frontend up sur http://localhost:5173
* MinIO accessible
* Token JWT valide

## Débogage
```bash
npx playwright test --headed
```

## CI
Intégration dans GitHub Actions sur `main`.
