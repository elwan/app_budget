# Changelog

## v1.13.0 - 2026-12-31
### Ajouts
- Endpoint `/reports/alerts` et bannière alertes budget sur le Dashboard

## v1.12.0 - 2026-12-27
### Ajouts
- Export comptable Excel `/reports/accounting.xlsx` avec résumé par catégorie

## v1.11.0 - 2026-12-27
### Ajouts
- Alertes budget proche limite : barre colorée (bleu/jaune/rouge) et messages à 60% et 80%

## v1.10.0 - 2026-12-27
### Ajouts
- Recherche globale dans le header (projets, transactions, tags)
- Export comptable CSV amélioré avec devise, type, fréquence, paiement, contrepartie, tags
- Renforcement sécurité inputs : longueur max, patterns étendus, validation tags

## v1.9.2 - 2026-12-27
### Ajouts
- Barre de progression globale budget sur le Dashboard
- Badge devise dans le tableau transactions
- Badge nombre de sous-projets et indentation visuelle des sous-projets
- Hints/placeholders renforcés sur Description, Tags et devise transactions

## v1.9.1 - 2026-12-18
### Corrections
- Correction parse Vite frontend : accolade manquante sur fermeture du `pagedTx.map` dans App.tsx
- Rebuild image `budget_app-frontend:latest` et redémarrage conteneur
- Validation build Vite sans erreur Babel

## v1.9.0 - 2026-12-18
### Ajouts
- Proposition de catégories basée sur mots-clés du nom projet avec bouton Appliquer
- Breakdown sous-projets avec total cumulé parent/enfants
- Audit sécurité inputs : détection heuristique de patterns suspects, blocage HTTP 400
- Upload documents atomique avec nettoyage orphelin MinIO en cas d’échec DB

### Modifications
- Désactivation Service Worker pour éviter erreur SSL avec certificat self-signed
- Correction build frontend et suppression hooks useState dans map

### Sécurité
- security_check sur création projet/transaction
- Validation upload fichier renforcée

## v1.7.0 - 2026-12-15
### Ajouts
- Catégories de projets avec liste par défaut personnalisable et ajout dynamique
- Breakdown par catégorie avec budget / dépenses / restant
- Hints et placeholders améliorés sur champs montants projets et transactions
- Multi-devises projets (budget_currency / advance_currency) avec sélecteurs
- Tags sur transactions avec saisie par virgules
- Sous-projets via parent_id avec affichage arborescent
- Barre de progression d'utilisation budget par projet
- Upload documents pour projets et transactions (reçus, factures, devis) avec Minio
- API /projects/{pid}/document et /projects/{pid}/documents
- Types de transaction : simple / récurrente avec fréquence hebdomadaire, mensuel, annuel
- Contrepartie payee et moyen de paiement avec listes dynamiques
- Colonnes Type, Fréquence, Paiement, Contrepartie dans le tableau transactions

### Modifications
- Types TypeScript frontend étendus pour parent_id, devises, tags
- Formulaire projet avec sélecteur catégorie, ajout catégorie dynamique
- Tableau transactions affiche montant original, devise, tags

### Corrections
- Correction erreurs de compilation TypeScript liées aux champs manquants
- Frontend rebuild avec nouvelles fonctionnalités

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
