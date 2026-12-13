import pytest
from fastapi.testclient import TestClient
from main import app

client = TestClient(app)

def test_register_and_login():
    # Register
    r = client.post("/auth/register", json={
        "email": "unit@test.com",
        "password": "secret123",
        "full_name": "Unit Test"
    })
    assert r.status_code == 200
    token = r.json()["access_token"]
    assert token

    # Login
    r2 = client.post("/auth/login", json={"email":"unit@test.com","password":"secret123"})
    assert r2.status_code == 200
    assert "access_token" in r2.json()

    # Me
    r3 = client.get("/me", headers={"Authorization": f"Bearer {token}"})
    assert r3.status_code == 200
    assert r3.json()["email"] == "unit@test.com"
