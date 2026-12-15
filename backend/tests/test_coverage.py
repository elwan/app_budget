from fastapi.testclient import TestClient
from main import app

client = TestClient(app)

def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status":"ok"}

def test_ready():
    r = client.get("/ready")
    # may be 200 or 503 depending on DB, just check status code exists
    assert r.status_code in (200, 503)
