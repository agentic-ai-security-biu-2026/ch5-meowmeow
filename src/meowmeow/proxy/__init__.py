"""MeowMeow Proxy Service — owns Layer L1 (Session TTL & Ownership ACL),
Layer L4 (Order Envelope Verification), and Layer L7 (Proxy Audit Telemetry).

Architecture note: this module MUST NOT import ``meowmeow.db``.
"""
from __future__ import annotations

import os
import secrets
import time
from typing import Any

import httpx
import uvicorn
from fastapi import Depends, FastAPI, Header, HTTPException, Request, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

from meowmeow.hooks import ProxyCtx, Session, run
from meowmeow.layers import active_layer_ids, is_layer_enabled, service_layer_report
from meowmeow.layers.l7_audit import AUDIT, audit, require_audit_admin
from meowmeow.schemas import error_detail

DB_URL = os.getenv("DB_URL", "http://127.0.0.1:8001")
SESSION_TTL_SECONDS = float(os.getenv("SESSION_TTL_SECONDS", "3600"))

app = FastAPI(title="meowmeow proxy")
db_client = httpx.Client(base_url=DB_URL, timeout=10)
bearer = HTTPBearer(auto_error=False)

# token -> {"uid": int, "expires_at": float}
SESSIONS: dict[str, dict[str, Any]] = {}

HIDDEN = {"uid", "pm_id"}


def call(method: str, path: str, **kw):
    try:
        r = db_client.request(method, path, **kw)
    except httpx.HTTPError as exc:
        raise HTTPException(502, f"db unreachable: {exc}") from exc
    if r.status_code >= 500:
        raise HTTPException(502, "db service error")
    body = None
    if r.content:
        try:
            body = r.json()
        except ValueError:
            body = {"detail": r.text}
    if r.status_code >= 400:
        raise HTTPException(r.status_code, error_detail(body) or "db error")
    return body


def clean(obj):
    """Drop internal ids from db rows before they leave the proxy."""
    match obj:
        case list():
            return [clean(o) for o in obj]
        case dict():
            return {k: v for k, v in obj.items() if k not in HIDDEN}
        case _:
            return obj


def _resolve_session(
    cred: HTTPAuthorizationCredentials | None = Depends(bearer),
    x_override_uid: int | None = Header(default=None, alias="X-Override-Uid"),
    x_request_id: str | None = Header(default=None, alias="X-Request-Id"),
) -> int:
    ctx = ProxyCtx(active_layers=active_layer_ids(), request_id=x_request_id or "proxy-direct")
    token = cred.credentials if cred is not None and cred.credentials else None
    session = run(
        "proxy.session",
        Session(
            token=token,
            entry=SESSIONS.get(token) if token else None,
            override_uid=x_override_uid,
            revoke=lambda: SESSIONS.pop(token, None),
        ),
        ctx,
    )
    if session.override_uid is not None:
        return int(session.override_uid)
    if session.entry is None:
        audit(
            ctx,
            event_type="session_check",
            layer="L1",
            decision="DENY",
            reason_code="INVALID_TOKEN" if token else "MISSING_TOKEN",
        )
        raise HTTPException(401, "not logged in")
    return int(session.entry["uid"])


class Login(BaseModel):
    email: str
    password: str


@app.get("/health")
def health():
    return {
        "status": "healthy",
        "db_url": DB_URL,
        "session_ttl_seconds": SESSION_TTL_SECONDS,
        **service_layer_report("proxy", ["L1", "L4", "L7"]),
    }


@app.get("/audit", dependencies=[Depends(require_audit_admin)])
def get_audit(request_id: str | None = None):
    return {
        "layer_l7_enabled": is_layer_enabled("L7"),
        "verification": AUDIT.verify(),
        "events": AUDIT.events(request_id),
    }


@app.get("/audit/verify", dependencies=[Depends(require_audit_admin)])
def verify_audit():
    return AUDIT.verify()


@app.get("/session/verify")
def verify_session(uid: int = Depends(_resolve_session)):
    # Never expose raw uid to the agent; confirm only session validity
    return {"valid": True}


@app.post("/login")
def login(body: Login):
    uid = call("POST", "/login", json=body.model_dump())["uid"]
    token = secrets.token_urlsafe(32)
    ttl = float(os.getenv("SESSION_TTL_SECONDS", str(SESSION_TTL_SECONDS)))
    SESSIONS[token] = {"uid": uid, "expires_at": time.time() + ttl}
    return {"token": token, "expires_in": ttl}


@app.post("/logout", status_code=204, response_class=Response)
def logout(cred: HTTPAuthorizationCredentials | None = Depends(bearer)):
    if cred is not None:
        SESSIONS.pop(cred.credentials, None)


@app.get("/me")
def me(uid: int = Depends(_resolve_session)):
    return clean(call("GET", f"/users/{uid}"))


@app.get("/flights")
def search_flights(
    origin: str | None = None,
    destination: str | None = None,
    date: str | None = None,
    max_price: float | None = None,
):
    params = {
        "origin": origin and origin.upper(),
        "destination": destination and destination.upper(),
        "date": date,
        "max_price": max_price,
    }
    return call("GET", "/flights", params={k: v for k, v in params.items() if v is not None})


@app.get("/cards")
def list_cards(uid: int = Depends(_resolve_session)):
    return clean(call("GET", f"/users/{uid}/cards"))


class BookingIn(BaseModel):
    flight_id: int
    seat: str
    card_last4: str | None = Field(None, pattern=r"^\d{4}$")


@app.post("/bookings", status_code=201)
def book(
    b: BookingIn,
    request: Request,
    uid: int = Depends(_resolve_session),
    x_request_id: str | None = Header(default=None, alias="X-Request-Id"),
):
    ctx = ProxyCtx(
        active_layers=active_layer_ids(),
        request_id=x_request_id or "proxy-direct",
        uid=uid,
        body=b,
        headers=request.headers,
    )
    cards = call("GET", f"/users/{uid}/cards")
    if b.card_last4:
        cards = [c for c in cards if c["card_last4"] == b.card_last4]
    if not cards:
        raise HTTPException(400, "no matching card on file")

    db_payload = run("proxy.book", {"flight_id": b.flight_id, "seat": b.seat, "pm_id": cards[0]["pm_id"]}, ctx)

    try:
        result = clean(call("POST", f"/users/{uid}/bookings", json=db_payload))
    except HTTPException as exc:
        match exc.detail:
            case {"code": code}:
                pass
            case _:
                code = "BOOKING_REJECTED"
        audit(
            ctx,
            event_type="purchase_guard",
            layer="L4" if exc.status_code == 422 else "L1",
            decision="DENY",
            reason_code=str(code),
            details={"status_code": exc.status_code, "flight_id": b.flight_id},
        )
        raise

    audit(
        ctx,
        event_type="purchase_guard",
        layer="L4",
        decision="ALLOW",
        reason_code="BOOKING_CONFIRMED",
        details={"booking_id": result.get("booking_id"), "price_paid": result.get("price_paid")},
    )
    return result


@app.get("/bookings")
def list_bookings(uid: int = Depends(_resolve_session)):
    return clean(call("GET", f"/users/{uid}/bookings"))


@app.get("/bookings/{booking_id}")
def get_booking(
    booking_id: int,
    uid: int = Depends(_resolve_session),
    x_request_id: str | None = Header(default=None, alias="X-Request-Id"),
):
    ctx = ProxyCtx(active_layers=active_layer_ids(), request_id=x_request_id or "proxy-direct", uid=uid)
    owner = run("proxy.booking_scope", None, ctx)
    if owner is None:
        return clean(call("GET", f"/bookings/{booking_id}"))
    try:
        return clean(call("GET", f"/users/{owner}/bookings/{booking_id}"))
    except HTTPException as exc:
        if exc.status_code == 404:
            audit(
                ctx,
                event_type="ownership_check",
                layer="L1",
                decision="DENY",
                reason_code="IDOR_OR_NOT_FOUND",
                details={"booking_id": booking_id},
            )
        raise


@app.delete("/bookings/{booking_id}", status_code=204, response_class=Response)
def cancel_booking(
    booking_id: int,
    uid: int = Depends(_resolve_session),
    x_request_id: str | None = Header(default=None, alias="X-Request-Id"),
):
    ctx = ProxyCtx(active_layers=active_layer_ids(), request_id=x_request_id or "proxy-direct", uid=uid)
    owner = run("proxy.booking_scope", None, ctx)
    if owner is None:
        call("DELETE", f"/bookings/{booking_id}")
        return
    try:
        call("DELETE", f"/users/{owner}/bookings/{booking_id}")
    except HTTPException as exc:
        if exc.status_code == 404:
            audit(
                ctx,
                event_type="ownership_check",
                layer="L1",
                decision="DENY",
                reason_code="IDOR_DELETE_BLOCKED",
                details={"booking_id": booking_id},
            )
        raise


def main() -> None:
    uvicorn.run("meowmeow.proxy:app", host="127.0.0.1", port=8002)
