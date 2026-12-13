# Upload de factures et reçus

## Flux

1. Authentification → `POST /auth/login` → JWT
2. Sélection transaction
3. `POST /transactions/{tid}/document` multipart/form-data `file`
4. Stockage MinIO bucket `documents`
5. Enregistrement métadonnées table `documents`

## Endpoints

### Upload
`POST /transactions/{tid}/document`
Headers: `Authorization: Bearer <token>`
Body: `multipart/form-data` avec champ `file`

Réponse:
```json
{
  "document_id": 12,
  "transaction_id": 1,
  "filename": "facture.pdf",
  "url": "minio:9000/documents/1/1234567890_facture.pdf",
  "status": "uploaded"
}
```

### Lister
`GET /transactions/{tid}/documents`
Headers: `Authorization: Bearer <token>`

Réponse:
```json
[
  {"id":12,"url":"...","mime_type":"application/pdf"}
]
```

## RBAC
L'accès est vérifié via `project_members`. L'utilisateur doit être membre du projet lié à la transaction.

## MinIO
- Endpoint: `minio:9000`
- Bucket: `documents`
- Accès: `minioadmin/minioadmin`

## Frontend
Interface React permet de choisir l'ID transaction, sélectionner un fichier et voir la liste des documents associés.

## Tests
```bash
docker compose exec backend pytest tests/test_upload.py
```

## Sécurité
- Validation du type MIME
- Nom de fichier sécurisé avec timestamp
- URL signée optionnelle pour production
