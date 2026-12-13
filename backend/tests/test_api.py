from fastapi.testclient import TestClient
from main import app
import uuid

client = TestClient(app)

def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status":"ok"}

def test_projects():
    # Need auth, register first
    email = f"proj{uuid.uuid4().hex[:8]}@test.com"
    r0 = client.post("/auth/register", json={"email":email,"password":"secret123","full_name":"Proj"})
    token = r0.json()["access_token"]
    r = client.get("/projects", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200
