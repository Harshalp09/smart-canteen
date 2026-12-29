from backend.security import hash_password, verify_password

def test_password_hash_round_trip():
    password = "Correct-Horse-Battery-42!"
    stored = hash_password(password)
    assert stored != password
    assert verify_password(password, stored)
    assert not verify_password("wrong-password", stored)
