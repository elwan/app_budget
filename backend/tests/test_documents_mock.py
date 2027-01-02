from unittest.mock import MagicMock, patch
from fastapi.testclient import TestClient
from main import app
import jwt
import datetime

client = TestClient(app)
SECRET_KEY = "change-me"

def make_token(user_id=1):
    payload = {"sub":user_id,"exp":datetime.datetime.utcnow()+datetime.timedelta(days=1)}
    return jwt.encode(payload, SECRET_KEY, algorithm="HS256")

@patch('main.get_conn')
@patch('main.require_project_access', return_value=True)
def test_list_documents(mock_req, mock_get_conn):
    mock_conn = MagicMock()
    mock_cur = MagicMock()
    mock_cur.fetchone.side_effect = [[1]]
    mock_cur.fetchall.return_value = [(1, 1, None, "http://url", "text/plain", "facture.txt", "1/facture.txt")]
    mock_conn.cursor.return_value = mock_cur
    mock_get_conn.return_value = mock_conn

    token = make_token(1)
    r = client.get("/transactions/1/documents", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200
    assert isinstance(r.json(), list)
