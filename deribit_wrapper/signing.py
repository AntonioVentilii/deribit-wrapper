"""Private key loading and message signing for client_signature authentication."""

from __future__ import annotations

import hashlib
import hmac
import os
from typing import Any

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec, ed25519, padding, rsa
from cryptography.hazmat.primitives.serialization import load_pem_private_key


def load_private_key(private_key: Any, password: str | bytes | None) -> Any:
    """Return the key object of a path or PEM content; a key object is returned as it is."""
    if not isinstance(private_key, (str, bytes)):
        return private_key
    try:
        return load_pem_private_key(
            _read_pem(private_key),
            password=password.encode("utf-8")
            if isinstance(password, str)
            else password,
        )
    except TypeError as exc:
        raise ValueError(
            "This private key is encrypted; pass private_key_password."
        ) from exc


def _read_pem(private_key: str | bytes) -> bytes:
    if isinstance(private_key, bytes):
        return private_key
    # a str without a PEM header is a path, not key material
    if "-----BEGIN" in private_key:
        return private_key.encode("utf-8")
    if not os.path.isfile(private_key):
        raise ValueError(
            f"private_key is neither PEM content nor a readable file: {private_key!r}"
        )
    with open(private_key, "rb") as f:
        return f.read()


def sign_with_secret(secret: str, message: bytes) -> str:
    """Return the HMAC-SHA256 signature of a message, in hex."""
    return hmac.new(secret.encode("utf-8"), message, hashlib.sha256).hexdigest()


def sign_with_private_key(private_key: Any, message: bytes) -> str:
    """Return the signature of a message with an Ed25519, RSA or EC key, in hex."""
    if isinstance(private_key, ed25519.Ed25519PrivateKey):
        return private_key.sign(message).hex()
    if isinstance(private_key, rsa.RSAPrivateKey):
        return private_key.sign(message, padding.PKCS1v15(), hashes.SHA256()).hex()
    if isinstance(private_key, ec.EllipticCurvePrivateKey):
        return private_key.sign(message, ec.ECDSA(hashes.SHA256())).hex()
    raise ValueError(
        f"Unsupported private key type for signing: {type(private_key).__name__}."
    )
