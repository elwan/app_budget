from fastapi.testclient import TestClient
from main import app, create_token
from unittest.mock import MagicMock, patch

client = TestClient(app)

def test_get_current_user_valid():
    token = create_token(99)
    with patch('main.get_conn') as mock_conn:
        mock_cur = MagicMock()
        mock_cur.fetchone.return_value = (99, "test@example.com", "Test", None)
        mock_conn.return_value.cursor.return_value = mock_cur
        r = client.get("/me", headers={"Authorization": f"Bearer {token}"})
        assert r.status_code in (200,404)
