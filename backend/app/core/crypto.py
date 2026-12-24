"""At-rest encryption for secrets stored in the database, keyed from SECRET_KEY."""

import base64
from functools import lru_cache
import logging

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives.hashes import SHA256
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from app.core.config import get_settings

logger = logging.getLogger("calcmateriais.security")

ENCRYPTED_PREFIX = "fernet:"
_KEY_CONTEXT = b"calcmateriais:secrets-at-rest:v1"


class SecretDecryptionError(RuntimeError):
    """The stored secret cannot be read with the current SECRET_KEY."""


@lru_cache(maxsize=4)
def _fernet(secret_key: str) -> Fernet:
    key = HKDF(algorithm=SHA256(), length=32, salt=None, info=_KEY_CONTEXT).derive(secret_key.encode())
    return Fernet(base64.urlsafe_b64encode(key))


def is_encrypted(value: str) -> bool:
    return value.startswith(ENCRYPTED_PREFIX)


def encrypt_secret(value: str) -> str:
    token = _fernet(get_settings().secret_key).encrypt(value.encode("utf-8")).decode("ascii")
    return f"{ENCRYPTED_PREFIX}{token}"


def decrypt_secret(value: str) -> str:
    """Return the plain secret; values without the prefix are legacy plain text."""
    if not is_encrypted(value):
        return value
    token = value.removeprefix(ENCRYPTED_PREFIX).encode("utf-8")
    try:
        return _fernet(get_settings().secret_key).decrypt(token).decode("utf-8")
    except InvalidToken as exc:
        logger.error("Segredo salvo não pôde ser descriptografado. O SECRET_KEY foi alterado?")
        raise SecretDecryptionError(
            "Não foi possível ler o segredo salvo. Se o SECRET_KEY foi alterado, cadastre-o novamente."
        ) from exc
