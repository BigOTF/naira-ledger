"""Deliver only account challenges. Never log recipient, code or provider response."""

import os

import httpx


def enabled():
    return all(
        os.getenv(key, "").strip() for key in ("RESEND_API_KEY", "RECOVERY_FROM")
    )


def send(address: str, code: str, purpose: str) -> bool:
    try:
        result = httpx.post(
            "https://api.resend.com/emails",
            headers={"Authorization": "Bearer " + os.environ["RESEND_API_KEY"]},
            json={
                "from": os.environ["RECOVERY_FROM"],
                "to": [address],
                "subject": f"Naira Ledger · {purpose}",
                "text": f"Enter {code} in Naira Ledger to {purpose}. It expires in 15 minutes. Never share it. Ignore this email if you didn't request it.",
            },
            timeout=8,
        )
        return result.is_success
    except httpx.HTTPError:
        return False
