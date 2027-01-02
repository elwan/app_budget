import uuid

from fastapi.testclient import TestClient

from main import app

client = TestClient(app)


def _token():
    email = f"pm{uuid.uuid4().hex[:8]}@test.com"
    r = client.post("/auth/register", json={"email": email, "password": "secret123", "full_name": "PM"})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


def test_payment_methods_seeded_and_crud():
    token = _token()
    headers = {"Authorization": f"Bearer {token}"}
    r = client.get("/payment_methods", headers=headers)
    assert r.status_code == 200, r.text
    names = {m["name"] for m in r.json()}
    assert {"Wave", "Orange Money", "MTN Money", "Autres"} <= names
    r = client.post("/payment_methods", json={"name": f"Perso {uuid.uuid4().hex[:8]}", "bank_name": "Wave", "account_number": "07 08 12 34 56", "card_number": "4539 1111 2222 3456"}, headers=headers)
    assert r.status_code == 201, r.text
    assert r.json()["account_number"] == "•••• 3456"
    method_id = r.json()["id"]
    r = client.put(f"/payment_methods/{method_id}", json={"name": r.json()["name"], "bank_name": "Wave", "account_number": "07 08 12 34 56", "card_number": "4539 9999 8888 7777"}, headers=headers)
    assert r.status_code == 200 and r.json()["card_number"] == "•••• 7777", r.text
    assert client.delete(f"/payment_methods/{method_id}", headers=headers).status_code == 204


def test_payees_crud_and_masking():
    token = _token()
    headers = {"Authorization": f"Bearer {token}"}
    r = client.post("/payees", json={"first_name": "Awa", "last_name": "Diallo", "type": "personne", "phone": "07 08 11 22 33", "email": "awa@example.com", "account_number": "CI 12 3456 7890", "mobile_money": "07 08 11 22 33"}, headers=headers)
    assert r.status_code == 201, r.text
    assert r.json()["name"] == "Awa Diallo"
    assert r.json()["account_number"] == "•••• 7890"
    payee_id = r.json()["id"]
    r = client.post("/payees", json={"company": f"Société {uuid.uuid4().hex[:8]}", "type": "entreprise", "phone": "01 02 03 04 05"}, headers=headers)
    assert r.status_code == 201, r.text
    assert client.post("/payees", json={"phone": "seul"}, headers=headers).status_code == 422
    r = client.put(f"/payees/{payee_id}", json={"first_name": "Awa", "last_name": "Diallo", "type": "personne", "phone": "07 99 88 77 66"}, headers=headers)
    assert r.status_code == 200 and r.json()["phone"] == "07 99 88 77 66", r.text
    assert client.delete(f"/payees/{payee_id}", headers=headers).status_code == 204


def test_expense_links_payment_method_and_payee():
    token = _token()
    headers = {"Authorization": f"Bearer {token}"}
    methods = client.get("/payment_methods", headers=headers).json()
    wave = next(m for m in methods if m["name"] == "Wave")
    r = client.post("/expenses", json={"label": "Loyer test", "kind": "fixe", "category": "Logement et charges", "subcategory": "Loyer ou crédit immobilier", "amount_xof": 1000, "expense_date": "2026-01-02", "payment_method_id": wave["id"]}, headers=headers)
    assert r.status_code == 201, r.text
    assert r.json()["payment_method_id"] == wave["id"]
    assert r.json()["payment_kind"] == "mobile_money"
    r = client.post("/expenses", json={"label": "Invalide", "kind": "fixe", "category": "Logement et charges", "subcategory": "Loyer ou crédit immobilier", "amount_xof": 100, "expense_date": "2026-01-02", "payment_method_id": 999999}, headers=headers)
    assert r.status_code == 422, r.text
