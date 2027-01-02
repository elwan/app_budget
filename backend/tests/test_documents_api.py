import uuid

from fastapi.testclient import TestClient

from main import app

client = TestClient(app)


def _token():
    email = f"doc{uuid.uuid4().hex[:8]}@test.com"
    r = client.post("/auth/register", json={"email": email, "password": "secret123", "full_name": "Doc"})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


def _project(token):
    r = client.post("/projects", json={"name": f"Doc {uuid.uuid4().hex[:8]}", "category": "Logement", "budget_initial_xof": 100000, "end_date": "2026-12-31"}, headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200, r.text
    return r.json()["id"]


def test_document_cycle_transaction_and_project():
    token = _token()
    headers = {"Authorization": f"Bearer {token}"}
    pid = _project(token)
    r = client.post("/transactions", json={"project_id": pid, "description": "Doc test", "amount_xof": 100, "transaction_date": "2026-01-01", "currency": "XOF"}, headers=headers)
    assert r.status_code == 200, r.text
    tid = r.json()["id"]
    # Upload transaction
    r = client.post(f"/transactions/{tid}/document", files={"file": ("facture.txt", b"version 1", "text/plain")}, headers=headers)
    assert r.status_code == 200, r.text
    doc_id = r.json()["document_id"]
    # Liste enrichie
    r = client.get(f"/transactions/{tid}/documents", headers=headers)
    assert r.status_code == 200 and any(d["id"] == doc_id and d["filename"] == "facture.txt" for d in r.json()), r.text
    # Visualisation et téléchargement
    r = client.get(f"/documents/{doc_id}/view", headers=headers)
    assert r.status_code == 200 and r.content == b"version 1"
    r = client.get(f"/documents/{doc_id}/download", headers=headers)
    assert r.status_code == 200 and r.content == b"version 1"
    # Remplacement
    r = client.put(f"/documents/{doc_id}", files={"file": ("facture-v2.txt", b"version 2", "text/plain")}, headers=headers)
    assert r.status_code == 200 and r.json()["filename"] == "facture-v2.txt", r.text
    r = client.get(f"/documents/{doc_id}/view", headers=headers)
    assert r.content == b"version 2"
    # Suppression
    assert client.delete(f"/documents/{doc_id}", headers=headers).status_code == 204
    assert client.get(f"/documents/{doc_id}/view", headers=headers).status_code == 404
    # Projet : upload + liste
    r = client.post(f"/projects/{pid}/document", files={"file": ("projet.txt", b"doc projet", "text/plain")}, headers=headers)
    assert r.status_code == 200, r.text
    r = client.get(f"/projects/{pid}/documents", headers=headers)
    assert r.status_code == 200 and len(r.json()) >= 1
    # Sans authentification : refusé
    assert client.get(f"/documents/{doc_id}/view").status_code in (401, 403)
