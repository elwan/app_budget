import uuid

from fastapi.testclient import TestClient

from main import app

client = TestClient(app)


def _token():
    email = f"coh{uuid.uuid4().hex[:8]}@test.com"
    r = client.post("/auth/register", json={"email": email, "password": "secret123", "full_name": "Coh"})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


def _project(token):
    r = client.post("/projects", json={"name": f"Coherence {uuid.uuid4().hex[:8]}", "category": "Logement", "budget_initial_xof": 100000, "end_date": "2026-12-31"}, headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200, r.text
    return r.json()["id"]


def test_project_end_date_must_be_after_start_date():
    token = _token()
    for start, end in (("2026-01-10", "2026-01-10"), ("2026-01-10", "2026-01-09")):
        r = client.post("/projects", json={"name": f"Dates {uuid.uuid4().hex[:8]}", "category": "Logement", "budget_initial_xof": 1000, "start_date": start, "end_date": end}, headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 422, r.text
    r = client.post("/projects", json={"name": f"Dates ok {uuid.uuid4().hex[:8]}", "category": "Logement", "budget_initial_xof": 1000, "start_date": "2026-01-10", "end_date": "2026-01-11"}, headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200, r.text


def test_project_parent_must_exist_and_not_be_itself():
    token = _token()
    pid = _project(token)
    r = client.put(f"/projects/{pid}", json={"name": f"Coherence {uuid.uuid4().hex[:8]}", "category": "Logement", "budget_initial_xof": 1000, "end_date": "2026-12-31", "parent_id": 999999}, headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 422, r.text
    r = client.put(f"/projects/{pid}", json={"name": f"Coherence {uuid.uuid4().hex[:8]}", "category": "Logement", "budget_initial_xof": 1000, "end_date": "2026-12-31", "parent_id": pid}, headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 422, r.text


def test_transaction_coherence_rules():
    token = _token()
    pid = _project(token)
    base = {"project_id": pid, "description": "Test coherence", "amount_xof": 100, "transaction_date": "2026-01-01", "currency": "XOF"}
    bad = [
        {**base, "transaction_type": "recurring"},
        {**base, "recurrence_frequency": "monthly"},
        {**base, "advance_id": 1},
        {**base, "exchange_rate": 650},
        {**base, "transaction_date": "2026-02-30"},
        {**base, "payment_method_id": 999999},
    ]
    for payload in bad:
        r = client.post("/transactions", json=payload, headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 422, (payload, r.text)
    r = client.post("/transactions", json=base, headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200, r.text


def test_auth_requires_valid_email_and_password_length():
    r = client.post("/auth/register", json={"email": "pas-un-email", "password": "secret123"})
    assert r.status_code == 422, r.text
    r = client.post("/auth/register", json={"email": f"court{uuid.uuid4().hex[:8]}@test.com", "password": "court"})
    assert r.status_code == 422, r.text
