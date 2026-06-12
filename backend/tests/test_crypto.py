from app.core.crypto import encrypt, decrypt


def test_roundtrip():
    token = "ya29.secret-graph-token"
    enc = encrypt(token)
    assert enc != token
    assert decrypt(enc) == token


def test_decrypt_none_is_none():
    assert decrypt(None) is None
    assert encrypt(None) is None
