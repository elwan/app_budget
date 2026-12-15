from fastapi.testclient import TestClient
from main import app

client = TestClient(app)

def test_metrics_endpoint():
    r = client.get("/metrics")
    assert r.status_code == 200
    assert b"http_requests_total" in r.content

def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status":"ok"}
