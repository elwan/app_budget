#!/usr/bin/env bash
set -e

echo "=== Vérification pré-exécution ==="
python3 agents/verification_agent.py

echo "=== Build & Démarrage ==="
docker compose up -d --build

echo "=== Reset DB ==="
sleep 5
docker compose exec -T db psql -U postgres -c "DROP DATABASE IF EXISTS budget_app;"
docker compose exec -T db psql -U postgres -c "CREATE DATABASE budget_app OWNER postgres;"

echo "=== Migration DB ==="
for f in migrations/*.sql; do
  echo "Applying $f"
  cat "$f" | docker compose exec -T db psql -U postgres -d budget_app
 done

echo "=== ETL ==="
docker compose exec backend python -m etl.load_all

echo "=== OK ==="
echo "Backend: http://localhost:8000/docs"
echo "Frontend: http://localhost:5173"
