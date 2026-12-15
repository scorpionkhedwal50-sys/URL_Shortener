from app.core.security import hash_password, verify_password


def test_password_hashing():
    password = "MyPassword123"

    hashed = hash_password(password)

    assert hashed != password
    assert verify_password(password, hashed)


def test_wrong_password():
    password = "MyPassword123"

    hashed = hash_password(password)

    assert not verify_password("WrongPassword123", hashed)


def test_password_hashes_are_different():
    password = "MyPassword123"

    hash1 = hash_password(password)
    hash2 = hash_password(password)

    assert hash1 != hash2