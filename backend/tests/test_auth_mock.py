from unittest.mock import MagicMock, patch
from fastapi.testclient import TestClient
from main import app

client = TestClient(app)

@patch('main.get_conn')
def test_register_success(mock_get_conn):
    mock_conn = MagicMock()
    mock_cur = MagicMock()
    mock_cur.fetchone.return_value = [1]
    mock_conn.cursor.return_value = mock_cur
    mock_get_conn.return_value = mock_conn

    payload = {"email": "u@test.com", "password": "pass1234", "full_name": "U"}
    r = client.post("/auth/register", json=payload)
    assert r.status_code == 200
    assert "access_token" in r.json()

@patch('main.get_conn')
def test_login_success(mock_get_conn):
    mock_conn = MagicMock()
    mock_cur = MagicMock()
    # mock password hash verification via pwd_context, skip by patching pwd_context
    with patch('main.pwd_context.verify', return_value=True):
        mock_cur.fetchone.return_value = [1, "hashed"]
        mock_conn.cursor.return_value = mock_cur
        mock_get_conn.return_value = mock_conn
        r = client.post("/auth/login", json={"email":"u@test.com","password":"pass123"})
        assert r.status_code == 200
        assert "access_token" in r.json()
