import hashlib
import hmac
import os

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from dotenv import load_dotenv

load_dotenv(".env.db")

_SCRYPT = dict(n=2**14, r=8, p=1, dklen=32)


def hash_password(password: str) -> tuple[bytes, bytes]:
    salt = os.urandom(16)
    return hashlib.scrypt(password.encode(), salt=salt, **_SCRYPT), salt


def verify_password(password: str, pw_hash: bytes, salt: bytes) -> bool:
    candidate = hashlib.scrypt(password.encode(), salt=salt, **_SCRYPT)
    return hmac.compare_digest(candidate, pw_hash)


def _key() -> bytes:
    key = os.environ.get("MEOWMEOW_DB_KEY")
    if not key:
        raise RuntimeError("MEOWMEOW_DB_KEY not set")
    return bytes.fromhex(key)


def encrypt(plaintext: str, context: str) -> bytes:
    nonce = os.urandom(12)
    return nonce + AESGCM(_key()).encrypt(nonce, plaintext.encode(), context.encode())


def decrypt(blob: bytes, context: str) -> str:
    return AESGCM(_key()).decrypt(blob[:12], blob[12:], context.encode()).decode()
