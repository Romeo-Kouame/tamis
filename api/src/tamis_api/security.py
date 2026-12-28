"""Secrets aléatoires, mots de passe et limites en mémoire."""

import hashlib
import hmac
import re
import secrets
import time
from threading import Lock

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from tamis_api.config import Settings

KEY_PREFIX = "tamis_"
FILE_PREFIX = "fichier_"
SHARE_PREFIX = "partage_"
SECRET = re.compile(r"(tamis_|fichier_|partage_)[A-Za-z0-9_-]{43}")

# Réglage recommandé par l'OWASP. Une vérification à la fois : 19 Mo de mémoire au maximum.
_hasher = PasswordHasher(time_cost=2, memory_cost=19 * 1024, parallelism=1)
_one_at_a_time = Lock()
_DECOY = _hasher.hash(secrets.token_urlsafe(16))


def new_secret(prefix: str = "") -> str:
    return prefix + secrets.token_urlsafe(32)


def digest(secret: str) -> bytes:
    """Suffisant pour un secret aléatoire de 256 bits, impossible à deviner."""
    return hashlib.sha256(secret.encode()).digest()


def hash_address(address: str, secret: str) -> bytes:
    return hmac.digest(secret.encode(), address.encode(), "sha256")


def _sealing_key(settings: Settings) -> bytes:
    return hmac.digest(settings.ip_hash_secret.encode(), b"tamis:sceau", "sha256")


def seal(settings: Settings, text: str) -> bytes:
    """Chiffre ce que l'API doit pouvoir relire. Une copie de la base seule ne le révèle pas."""
    nonce = secrets.token_bytes(12)
    return nonce + AESGCM(_sealing_key(settings)).encrypt(nonce, text.encode(), None)


def open_sealed(settings: Settings, sealed: bytes) -> str:
    return AESGCM(_sealing_key(settings)).decrypt(sealed[:12], sealed[12:], None).decode()


def hash_password(password: str) -> str:
    with _one_at_a_time:
        return _hasher.hash(password)


def password_matches(stored: str | None, password: str) -> bool:
    """Sans compte, un hachage fictif est vérifié : la durée ne révèle pas si l'email existe."""
    with _one_at_a_time:
        try:
            return _hasher.verify(stored or _DECOY, password) and stored is not None
        except VerificationError, InvalidHashError:
            return False


class RateLimiter:
    """Nombre de requêtes par période et par identité. En mémoire : il n'y a qu'un serveur."""

    def __init__(self, limit: int, seconds: int = 60) -> None:
        self._limit, self._seconds = limit, seconds
        self._counts: dict[str, int] = {}
        self._period = 0
        self._lock = Lock()

    def wait_seconds(self, identity: str) -> int:
        """0 si la requête est acceptée ; sinon, le temps à attendre."""
        now = int(time.time())
        with self._lock:
            if now // self._seconds != self._period:
                self._period = now // self._seconds
                self._counts.clear()
            count = self._counts.get(identity, 0) + 1
            self._counts[identity] = count
        return 0 if count <= self._limit else self._seconds - now % self._seconds
