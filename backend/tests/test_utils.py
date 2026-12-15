from main import create_token, SECRET_KEY
import jwt

def test_create_token():
    token = create_token(42)
    payload = jwt.decode(token, SECRET_KEY, algorithms=["HS256"])
    assert payload["sub"] == 42
    assert "exp" in payload

def test_create_token_different_users():
    t1 = create_token(1)
    t2 = create_token(2)
    assert t1 != t2
