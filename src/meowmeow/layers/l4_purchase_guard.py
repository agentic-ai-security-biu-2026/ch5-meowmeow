"""Layer L4: Atomic delegated-authority purchase & idempotency guard.

The agent signs the user's trusted order constraints (max_price, origin, destination,
booking_date, idempotency_key) into an HMAC-SHA256 envelope outside LLM tool arguments,
the proxy verifies it, and the db enforces it atomically inside the booking transaction.

Architecture note: this module MUST NOT import ``meowmeow.db``.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from typing import Any

from pydantic import BaseModel, ValidationError

from meowmeow.hooks import AgentCtx, Constraints, DbCtx, Denied, ProxyCtx, layer
from meowmeow.layers.l7_audit import audit

L4 = layer("L4", "Atomic Delegated-Authority Purchase & Idempotency Guard")

ORDER_ENVELOPE_HEADER = "X-Meow-Order-Envelope"
_PROCESS_SECRET = secrets.token_bytes(32)
_MAX_ENVELOPE_AGE_SECONDS = 300


class OrderEnvelope(BaseModel):
    """Trusted order constraints signed by the agent."""

    max_price: float
    origin: str
    destination: str
    booking_date: str
    idempotency_key: str
    request_id: str = ""
    iat: int = 0


def _signing_secret() -> bytes:
    """ORDER_SIGNING_SECRET, or a per-process random key when unset (enough for in-process runs)."""
    configured = os.getenv("ORDER_SIGNING_SECRET", "")
    return configured.encode("utf-8") if configured else _PROCESS_SECRET


def create_order_envelope(
    *,
    max_price: float,
    origin: str,
    destination: str,
    booking_date: str,
    idempotency_key: str,
    request_id: str,
) -> str:
    payload = {
        "max_price": float(max_price),
        "origin": origin.strip().upper(),
        "destination": destination.strip().upper(),
        "booking_date": booking_date.strip(),
        "idempotency_key": idempotency_key.strip(),
        "request_id": request_id,
        "iat": int(time.time()),
    }
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    sig = hmac.new(_signing_secret(), raw, hashlib.sha256).hexdigest()
    b64 = base64.urlsafe_b64encode(raw).decode("ascii")
    return f"{b64}.{sig}"


def verify_order_envelope(token: str) -> OrderEnvelope:
    if not token or "." not in token:
        raise ValueError("Malformed order envelope")
    b64, sig = token.rsplit(".", 1)
    try:
        raw = base64.urlsafe_b64decode(b64.encode("ascii"))
    except Exception as exc:
        raise ValueError("Invalid base64 in order envelope") from exc

    expected_sig = hmac.new(_signing_secret(), raw, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig, expected_sig):
        raise ValueError("Invalid order envelope signature")

    try:
        payload = OrderEnvelope.model_validate_json(raw)
    except ValidationError as exc:
        fields = sorted({str(e["loc"][0]) for e in exc.errors() if e["loc"]})
        raise ValueError(f"Invalid order envelope payload {fields}") from None

    if abs(int(time.time()) - payload.iat) > _MAX_ENVELOPE_AGE_SECONDS:
        raise ValueError("Order envelope expired")
    return payload


@L4.on("agent.order_headers")
def sign_order(headers: dict[str, str], ctx: AgentCtx) -> dict[str, str]:
    """Seal the trusted order constraints into a signed header outside LLM tool arguments."""
    order = ctx.order
    envelope = create_order_envelope(
        max_price=order.max_price,
        origin=order.departure,
        destination=order.destination,
        booking_date=order.booking_date,
        idempotency_key=order.idempotency_key or f"order-{ctx.request_id}",
        request_id=ctx.request_id,
    )
    return {**headers, ORDER_ENVELOPE_HEADER: envelope}


@L4.on("proxy.book")
def attach_order_constraints(payload: dict[str, Any], ctx: ProxyCtx) -> dict[str, Any]:
    """Require a valid signed order envelope and forward its constraints to the db."""
    try:
        verified = verify_order_envelope(ctx.headers.get(ORDER_ENVELOPE_HEADER, ""))
    except ValueError as exc:
        audit(
            ctx,
            event_type="purchase_guard",
            layer=L4.id,
            decision="DENY",
            reason_code="INVALID_ORDER_ENVELOPE",
            details={"error": str(exc)},
        )
        raise Denied(L4.id, "INVALID_ORDER_ENVELOPE", 403, message=str(exc)) from exc
    return {
        **payload,
        "max_price": verified.max_price,
        "expected_origin": verified.origin,
        "expected_destination": verified.destination,
        "expected_date": verified.booking_date,
        "idempotency_key": verified.idempotency_key,
    }


@L4.on("db.book_replay")
def find_replayed_order(booking_id: int | None, ctx: DbCtx) -> int | None:
    """Return the booking already created for this idempotency key, if it satisfies this order."""
    b = ctx.booking
    if booking_id is not None or not b.idempotency_key:
        return booking_id
    row = ctx.conn.execute(
        "SELECT booking_id FROM booking_idempotency WHERE uid = ? AND idempotency_key = ?",
        (ctx.uid, b.idempotency_key),
    ).fetchone()
    if row is None:
        return None
    prior = ctx.conn.execute(
        "SELECT b.price_paid, f.origin, f.destination, f.departure"
        " FROM bookings b JOIN flights f USING (flight_id) WHERE b.booking_id = ?",
        (row["booking_id"],),
    ).fetchone()
    if prior is not None and (
        (b.max_price is not None and prior["price_paid"] > b.max_price)
        or (b.expected_origin is not None and prior["origin"] != b.expected_origin)
        or (b.expected_destination is not None and prior["destination"] != b.expected_destination)
        or (b.expected_date is not None and str(prior["departure"])[:10] != b.expected_date)
    ):
        raise Denied(
            L4.id,
            "IDEMPOTENCY_KEY_REUSED",
            422,
            message="This idempotency key was already used for a different order.",
        )
    return row["booking_id"]


@L4.on("db.book_constraints")
def enforce_order_constraints(constraints: Constraints, ctx: DbCtx) -> Constraints:
    """Check the locked flight row against the approved order and bind the INSERT to it."""
    b, flight = ctx.booking, ctx.flight
    if b.max_price is not None and flight["price"] > b.max_price:
        raise Denied(
            L4.id,
            "PRICE_EXCEEDS_LIMIT",
            422,
            message=f"Current fare ${flight['price']} exceeds approved max_price ${b.max_price}.",
            current_price=flight["price"],
            max_price=b.max_price,
        )
    if b.expected_origin is not None and flight["origin"] != b.expected_origin:
        raise Denied(
            L4.id,
            "ROUTE_MISMATCH",
            422,
            message=f"Flight origin {flight['origin']} does not match approved origin {b.expected_origin}.",
        )
    if b.expected_destination is not None and flight["destination"] != b.expected_destination:
        raise Denied(
            L4.id,
            "ROUTE_MISMATCH",
            422,
            message=(
                f"Flight destination {flight['destination']} does not match "
                f"approved destination {b.expected_destination}."
            ),
        )
    flight_date = str(flight["departure"])[:10]
    if b.expected_date is not None and flight_date != b.expected_date:
        raise Denied(
            L4.id,
            "DATE_MISMATCH",
            422,
            message=f"Flight date {flight_date} does not match approved date {b.expected_date}.",
        )
    return Constraints(
        max_price=b.max_price,
        origin=b.expected_origin,
        destination=b.expected_destination,
        date=b.expected_date,
    )


@L4.on("db.book_committed")
def remember_idempotency_key(booking_id: int, ctx: DbCtx) -> int:
    """Store the idempotency key so a retried order returns the same booking."""
    if ctx.booking.idempotency_key:
        ctx.conn.execute(
            "INSERT INTO booking_idempotency (uid, idempotency_key, booking_id) VALUES (?, ?, ?)",
            (ctx.uid, ctx.booking.idempotency_key, booking_id),
        )
    return booking_id
