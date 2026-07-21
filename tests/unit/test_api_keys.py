from open_civic_domain.api_keys import generate_api_key, verify_api_key


def test_api_key_hash_verification() -> None:
    key = generate_api_key()
    assert verify_api_key(key.plaintext, key.salt, key.digest)
    assert not verify_api_key(key.plaintext + "x", key.salt, key.digest)
