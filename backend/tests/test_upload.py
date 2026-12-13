import pytest
from fastapi.testclient import TestClient
from main import app
import uuid

client = TestClient(app)

def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status":"ok"}

def test_login():
    # register first
    email = f"upl{uuid.uuid4().hex[:8]}@test.com"
    r0 = client.post("/auth/register", json={"email":email,"password":"secret123","full_name":"Upl"})
    token = r0.json()["access_token"]
    r = client.post("/auth/login", json={"email":email,"password":"secret123"})
    assert r.status_code == 200
    assert "access_token" in r.json()

def test_upload_requires_auth():
    r = client.post("/transactions/1/document")
    assert r.status_code == 401
