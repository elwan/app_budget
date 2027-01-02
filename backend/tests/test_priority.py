import uuid

from fastapi.testclient import TestClient

from main import app

client = TestClient(app)


def _token():
    email = f"prio{uuid.uuid4().hex[:8]}@test.com"
    r = client.post("/auth/register", json={"email": email, "password": "secret123", "full_name": "Prio"})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


def test_priority_create_list_update_and_duplicate():
    token = _token()
    name = f"Priorité {uuid.uuid4().hex[:8]}"
    r = client.post("/projects", json={"name": name, "category": "Logement", "budget_initial_xof": 1000, "end_date": "2026-12-31", "priority": "haute"}, headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200, r.text
    assert r.json()["priority"] == "haute"
    project_id = r.json()["id"]
    # Doublon exact et insensible à la casse
    for dup in (name, name.upper()):
        r = client.post("/projects", json={"name": dup, "category": "Logement", "budget_initial_xof": 1000, "end_date": "2026-12-31"}, headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 409, r.text
    # Valeur invalide
    r = client.post("/projects", json={"name": f"Autre {uuid.uuid4().hex[:8]}", "category": "Logement", "budget_initial_xof": 1000, "end_date": "2026-12-31", "priority": "urgente"}, headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 422, r.text
    # Mise à jour de la priorité
    r = client.put(f"/projects/{project_id}", json={"name": name, "category": "Logement", "budget_initial_xof": 1000, "end_date": "2026-12-31", "priority": "faible"}, headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200, r.text
    assert r.json()["priority"] == "faible"
    # Renommage vers un nom existant : 409
    r = client.put(f"/projects/{project_id}", json={"name": "Contruction Villa", "category": "Logement", "budget_initial_xof": 1000, "end_date": "2026-12-31"}, headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 409, r.text
