"""PII masking for non-admin roles."""

from __future__ import annotations


def mask_email(email: str) -> str:
    """jane.doe@example.com -> j*******@example.com"""
    if "@" not in email:
        return "***"
    local, domain = email.split("@", 1)
    if not local:
        return f"***@{domain}"
    return f"{local[0]}{'*' * max(len(local) - 1, 3)}@{domain}"
