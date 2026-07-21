from __future__ import annotations

import hashlib
import hmac
import os
import secrets
from dataclasses import dataclass


@dataclass(frozen=True)
class GeneratedKey:
    plaintext: str
    prefix: str
    salt: bytes
    digest: bytes


def _digest(secret: str, salt: bytes) -> bytes:
    return hashlib.scrypt(
        secret.encode("utf-8"),
        salt=salt,
        n=2**14,
        r=8,
        p=1,
        dklen=32,
    )


def generate_api_key() -> GeneratedKey:
    token = secrets.token_urlsafe(32)
    plaintext = f"oca_{token}"
    prefix = plaintext[:12]
    salt = os.urandom(16)
    return GeneratedKey(plaintext, prefix, salt, _digest(plaintext, salt))


def verify_api_key(plaintext: str, salt: bytes, expected_digest: bytes) -> bool:
    return hmac.compare_digest(_digest(plaintext, salt), expected_digest)
