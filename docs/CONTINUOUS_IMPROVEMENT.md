# Amélioration Continue - Agent Vérification

## Agent Vérification Pré-exécution
Rôle : bloquer tout build/déploiement si un pré-requis manque.

Process :
1. Pre-flight check `agents/verification_agent.py`
2. Lint + tests unitaires
3. Build
4. Déploiement
5. Post-deployment smoke tests

## Checklist automatique
- Fichiers obligatoires présents
- Dépendances package.json / requirements.txt complètes
- Dockerfile valide
- Schéma DB présent
- ETL mapping valide

## Intégration CI
```yaml
- name: Verification Agent
  run: python agents/verification_agent.py
- name: Build
  run: docker compose up --build -d
```

Toute erreur bloque la pipeline.
