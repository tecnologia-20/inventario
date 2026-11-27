"""Primitivas criptográficas de acceso (stdlib únicamente). docs/05 — R13/R17."""
from __future__ import annotations

import hashlib
import hmac
import secrets

ITERACIONES_PBKDF2 = 390_000


def hash_password(password: str) -> str:
    """pbkdf2$<iter>$<salt_hex>$<hash_hex>"""
    salt = secrets.token_hex(16)
    digesto = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), bytes.fromhex(salt), ITERACIONES_PBKDF2
    )
    return f"pbkdf2${ITERACIONES_PBKDF2}${salt}${digesto.hex()}"


def verificar_password(password: str, almacenado: str) -> bool:
    try:
        _, iteraciones, salt, digesto = almacenado.split("$")
        nuevo = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), bytes.fromhex(salt), int(iteraciones)
        )
        return hmac.compare_digest(nuevo.hex(), digesto)
    except (ValueError, AttributeError):
        return False


def nuevo_token_sesion() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
