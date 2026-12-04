"""Verify GitHub signed the exact bytes received by FastAPI."""

import hashlib
import hmac

from fastapi import HTTPException


def verify_signature(body: bytes, signature: str | None, secret: str) -> None:
    expected = "sha256=" + hmac.new(
        secret.encode("utf-8"), body, hashlib.sha256
    ).hexdigest()
    if not signature or not hmac.compare_digest(expected.encode(), signature.encode()):
        raise HTTPException(status_code=401, detail="Invalid webhook signature.")
