from unittest.mock import MagicMock, patch
from fastapi.testclient import TestClient
from main import app
import jwt

client = TestClient(app)
SECRET_KEY = "change-me"

def make_token(user_id=1):
    import datetime
    payload = {"sub":user_id,"exp":datetime.datetime.utcnow()+datetime.timedelta(days=1)}
    return jwt.encode(payload, SECRET_KEY, algorithm="HS256")

def auth_header(token):
    return {"Authorization": f"Bearer {token}"}

@patch('main.get_conn')
def test_create_project(mock_get_conn):
    mock_conn = MagicMock()
    mock_cur = MagicMock()
    # uniqueness check: no duplicate, then INSERT returns project id
    mock_cur.fetchone.side_effect = [None, [10]]
    mock_conn.cursor.return_value = mock_cur
    mock_get_conn.return_value = mock_conn

    token = make_token(1)
    payload = {"name":"Test","category":"Cat","budget_initial_xof":1000,"advance_xof":100,"status":"active","end_date":"2026-12-31"}
    r = client.post("/projects", json=payload, headers=auth_header(token))
    assert r.status_code == 200
    assert r.json()["id"] == 10

@patch('main._validate_budget_chain')
@patch('main.require_project_access', return_value=True)
@patch('main.get_conn')
def test_create_transaction(mock_get_conn, _mock_access, _mock_validate):
    mock_conn = MagicMock()
    mock_cur = MagicMock()
    # Funding-source lookup then INSERT ... RETURNING id (via get_conn mocké).
    mock_cur.fetchone.return_value = [1]
    mock_conn.cursor.return_value = mock_cur
    mock_get_conn.return_value = mock_conn

    token = make_token(1)
    payload = {"project_id":1,"description":"Test","amount_xof":100,"transaction_date":"2025-01-01","currency":"XOF"}
    r = client.post("/transactions", json=payload, headers=auth_header(token))
    assert r.status_code == 200
    assert r.json()["project_id"] == 1
