from fastapi.testclient import TestClient
from main import app

client = TestClient(app)

def test_rate_limit_headers_on_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.headers.get("X-RateLimit-IP-Limit") is not None

def test_ready_headers():
    r = client.get("/ready")
    assert "X-RateLimit-IP-Limit" in r.headers
