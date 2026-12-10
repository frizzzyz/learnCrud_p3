from app.security import hash_password, verify_password


def test_hash_is_layered_and_not_plaintext():
    stored = hash_password("rahasia-uji-123")
    assert stored.startswith("v4$")
    assert "rahasia-uji-123" not in stored
    # Dua hash dari kata sandi sama harus beda (salt acak).
    assert stored != hash_password("rahasia-uji-123")


def test_verify_accepts_correct_and_rejects_wrong():
    stored = hash_password("rahasia-uji-123")
    assert verify_password("rahasia-uji-123", stored) is True
    assert verify_password("rahasia-uji-124", stored) is False
    assert verify_password("", stored) is False


def test_tampered_hash_rejected():
    stored = hash_password("rahasia-uji-123")
    parts = stored.split("$")
    parts[-1] = "0" * len(parts[-1])
    assert verify_password("rahasia-uji-123", "$".join(parts)) is False
