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
@patch('main.Minio')
@patch('main.require_project_access', return_value=True)
def test_upload_document_full(mock_req, mock_minio_cls, mock_get_conn):
    mock_conn = MagicMock()
    mock_cur = MagicMock()
    mock_cur.fetchone.side_effect = [[1], [42]]
    mock_conn.cursor.return_value = mock_cur
    mock_get_conn.return_value = mock_conn

    mock_minio = MagicMock()
    mock_minio_cls.return_value = mock_minio

    token = make_token(1)
    files = {"file": ("test.txt", b"data", "text/plain")}
    r = client.post("/transactions/1/document", headers={"Authorization": f"Bearer {token}"}, files=files)
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "uploaded"
    assert data["document_id"] == 42
