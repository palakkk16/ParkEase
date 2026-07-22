"""Razorpay order create + signature verify (stdlib only — no extra dependency)."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import urllib.error
import urllib.request
from decimal import Decimal

from fastapi import HTTPException, status

from app.config import settings


def razorpay_configured() -> bool:
    key = (settings.RAZORPAY_KEY_ID or "").strip()
    secret = (settings.RAZORPAY_KEY_SECRET or "").strip()
    return bool(key and secret and not key.startswith("rzp_test_replace"))


def _basic_auth_header() -> str:
    raw = f"{settings.RAZORPAY_KEY_ID}:{settings.RAZORPAY_KEY_SECRET}".encode()
    return "Basic " + base64.b64encode(raw).decode()


def _api_request(method: str, path: str, payload: dict | None = None) -> dict:
    if not razorpay_configured():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "Razorpay is not configured. Add RAZORPAY_KEY_ID and "
                "RAZORPAY_KEY_SECRET to .env (test keys from razorpay.com dashboard)."
            ),
        )

    body = None if payload is None else json.dumps(payload).encode()
    req = urllib.request.Request(
        f"https://api.razorpay.com/v1{path}",
        data=body,
        method=method,
        headers={
            "Authorization": _basic_auth_header(),
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.loads(resp.read().decode())
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode()
        try:
            parsed = json.loads(detail)
            msg = parsed.get("error", {}).get("description") or detail
        except Exception:
            msg = detail or str(exc)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Razorpay error: {msg}",
        ) from exc
    except urllib.error.URLError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Could not reach Razorpay: {exc.reason}",
        ) from exc


def amount_to_paise(amount: Decimal) -> int:
    paise = int((Decimal(amount) * 100).quantize(Decimal("1")))
    if paise < 100:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Amount must be at least ₹1.00 for Razorpay",
        )
    return paise


def create_order(
    *,
    amount: Decimal,
    reservation_id: int,
    qr_token: str,
    slot_number: str,
) -> dict:
    paise = amount_to_paise(amount)
    order = _api_request(
        "POST",
        "/orders",
        {
            "amount": paise,
            "currency": "INR",
            "receipt": f"pe_{reservation_id}_{qr_token[:8]}",
            "notes": {
                "reservation_id": str(reservation_id),
                "qr_token": qr_token,
                "slot_number": slot_number,
            },
        },
    )
    return {
        "key_id": settings.RAZORPAY_KEY_ID.strip(),
        "order_id": order["id"],
        "amount": paise,
        "currency": "INR",
        "reservation_id": reservation_id,
        "name": "ParkEase",
        "description": f"Parking · {slot_number}",
    }


def verify_payment_signature(
    order_id: str,
    payment_id: str,
    signature: str,
) -> None:
    secret = settings.RAZORPAY_KEY_SECRET.strip().encode()
    payload = f"{order_id}|{payment_id}".encode()
    expected = hmac.new(secret, payload, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, signature):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid Razorpay signature — payment not verified",
        )


def fetch_order(order_id: str) -> dict:
    return _api_request("GET", f"/orders/{order_id}")


def fetch_payment(payment_id: str) -> dict:
    return _api_request("GET", f"/payments/{payment_id}")
