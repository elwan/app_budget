from fastapi.testclient import TestClient
from main import app

client = TestClient(app)

def test_rate_limit_headers_present():
    # health endpoint should return rate limit headers
    r = client.get("/health")
    assert r.status_code == 200
    assert "X-RateLimit-IP-Limit" in r.headers
