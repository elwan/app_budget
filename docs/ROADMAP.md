# Roadmap & Suivi Strict

## Phase 1 - Discovery & Modélisation
- [x] Analyse qualité données CSV
- [x] Schéma PostgreSQL ACID
- [x] Mapping colonne à colonne
- [x] Validation mapping avec utilisateur

## Phase 2 - Data & ETL
- [x] Script ETL Python pandas/psycopg2
- [x] Tests d'intégrité ACID, rollback
- [x] Migration des CSV historiques - 40 projets, 57 transactions
- [x] Tests de non-régression données

## Phase 3 - Backend API
- [x] FastAPI scaffold
- [x] Auth JWT + RBAC par projet
- [x] Endpoints Projects, Transactions, Budgets, Payments, Documents
- [x] Tests pytest 86% coverage

## Phase 4 - Frontend Web
- [x] React Vite scaffold
- [x] Dashboard solde/restant/déficit
- [x] Upload factures
- [x] Tests Playwright E2E
- [x] PWA offline, TLS Traefik
- [x] v1.7 : Catégories projets, breakdown, tags transactions, multi-devises, sous-projets, placeholders/hints
- [x] v1.7.1 : Correction Bad Gateway Traefik, hardening validation inputs, sécurisation uploads, audit sécurité
- [x] v1.7.2 : UI upload documents per-line projets/transactions, correction hooks React.useState dans map, build frontend réussi
- [x] v1.8.0 : Multi-devises avec conversion en XOF, export comptable CSV, hints UI montants
- [x] v1.9.0 : Audit sécurité inputs, proposition catégories, breakdown sous-projets, liaison documents dynamique
- [x] v1.9.1 : Correction parse Vite frontend App.tsx – accolade manquante sur fermeture map transactions, rebuild image frontend, redémarrage conteneur
- [x] v1.9.2 : Barre progression globale budget, badge devise transactions, badge nombre sous-projets et indentation visuelle
- [x] v1.10.0 : Recherche globale header, export comptable CSV amélioré, renforcement sécurité inputs
- [x] v1.11.0 : Alertes budget proche limite (60%/80%)
- [x] v1.12.0 : Export comptable Excel avec résumé par catégorie
- [x] v1.13.0 : Endpoint `/reports/alerts` et bannière alertes budget Dashboard

## Phase 5 - Mobile
- [x] Expo React Native scaffold
- [x] Screens principales + React Navigation
- [ ] Tests Detox

## Phase 6 - DevOps & QA
- [x] Docker Compose prod avec Traefik TLS
- [x] CI/CD GitHub Actions
- [x] Tests automatisés + rapport
- [x] Audit sécurité + rate-limit

## Phase 7 - Documentation & Release
- [x] CHANGELOG v1.2.1
- [x] PRODUCTION_RUNBOOK.md
- [x] Tag v1.2.1 push GitHub

## Gouvernance
Chaque phase = Definition of Done + Checklist tests + Revue agent.
