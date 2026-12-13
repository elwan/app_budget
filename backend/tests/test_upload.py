import pytest
from fastapi.testclient import TestClient
from main import app

client = TestClient(app)

def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status":"ok"}

def test_login():
    r = client.post("/auth/login")
    assert r.status_code == 200
    token = r.json()["access_token"]
    assert token

def test_upload_requires_auth():
    r = client.post("/transactions/1/document")
    assert r.status_code == 401
