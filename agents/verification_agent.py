"""
Agent de vérification pré-exécution
Vérifie l'intégrité du projet avant tout build/déploiement
"""
import json, sys, os
from pathlib import Path

ROOT = Path('/Users/walyndiaye/.lmstudio/apps/bionic/projects/d49037d8-47f4-5808-9028-c707de117f8f/workspace/budget_app')

checks = []

def check(path, desc):
    ok = Path(path).exists()
    checks.append((desc, ok))
    return ok

# Structure
check(f'{ROOT}/docker-compose.yml','docker-compose.yml présent')
check(f'{ROOT}/backend/Dockerfile','backend Dockerfile présent')
check(f'{ROOT}/frontend/Dockerfile','frontend Dockerfile présent')
check(f'{ROOT}/migrations/01_schema.sql','schema présent')

# Frontend deps
pkg = json.loads((ROOT/'frontend/package.json').read_text())
deps_ok = '@vitejs/plugin-react' in pkg.get('devDependencies',{})
checks.append(('frontend @vitejs/plugin-react présent', deps_ok))

# Backend deps
backend_req = (ROOT/'backend/requirements.txt').read_text()
checks.append(('backend fastapi présent', 'fastapi' in backend_req))

# Rapport
print('=== Vérification pré-exécution ===')
for d,ok in checks:
    print(f"[{'OK' if ok else 'KO'}] {d}")
if all(ok for _,ok in checks):
    print('Tous les checks passent. Build autorisé.')
    sys.exit(0)
else:
    print('Checks en échec. Corriger avant exécution.')
    sys.exit(1)
