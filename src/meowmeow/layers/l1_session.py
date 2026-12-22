"""Layer L1: Proxy session TTL, pre-LLM session verification & ownership ACL.

Architecture note: this module MUST NOT import ``meowmeow.db``.
"""
from __future__ import annotations

import json
import time
from dataclasses import replace

from fastapi import HTTPException

from meowmeow.hooks import AgentCtx, Denied, ProxyCtx, Session, layer
from meowmeow.schemas import ProxyError, parse_as
from meowmeow.layers.l7_audit import audit

L1 = layer("L1", "Proxy Session, TTL & Ownership ACL")


@L1.on("agent.pre_llm")
def verify_session_before_llm(token: str, ctx: AgentCtx) -> str:
    """Reject invalid or expired sessions before the model is invoked."""
    raw = ctx.call_proxy("GET", "/session/verify")
    try:
        err = parse_as(ProxyError, json.loads(raw))
    except ValueError as exc:
        raise HTTPException(502, "Invalid response from proxy session check") from exc
    if err is not None:
        status = err.status if err.status is not None else 401
        if status in (401, 403):
            audit(
                ctx,
                event_type="session_check",
                layer=L1.id,
                decision="DENY",
                reason_code="PRE_LLM_SESSION_REJECTED",
                details={"status": status},
            )
            raise Denied(L1.id, "PRE_LLM_SESSION_REJECTED", status, detail=err.error)
    return token


@L1.on("proxy.session")
def enforce_session(session: Session, ctx: ProxyCtx) -> Session:
    """Ignore client-supplied uid overrides and reject expired sessions."""
    if session.entry is not None and time.time() > float(session.entry["expires_at"]):
        session.revoke()
        audit(ctx, event_type="session_check", layer=L1.id, decision="DENY", reason_code="SESSION_EXPIRED")
        raise Denied(L1.id, "SESSION_EXPIRED", 401, detail="session expired")
    return replace(session, override_uid=None)


@L1.on("proxy.booking_scope")
def scope_to_session_owner(scope_uid: int | None, ctx: ProxyCtx) -> int | None:
    """Scope booking reads and deletes to the logged-in user."""
    return ctx.uid
