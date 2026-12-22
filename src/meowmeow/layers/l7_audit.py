"""Layer L7: Tamper-evident SHA-256 hash-chained security audit trail & anomaly telemetry.

Records enforcement decisions, tool denials, DLP redactions, purchase-guard rejections,
and silent-ignore/anomaly signals across agent and proxy without storing secrets.

Architecture note: this module MUST NOT import ``meowmeow.db``.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import threading
from datetime import datetime, timezone
from functools import singledispatch
from pathlib import Path
from typing import Any, Sequence

from fastapi import Header, HTTPException

from meowmeow.hooks import AgentCtx, Ctx, Output, layer
from meowmeow.layers import ALL_LAYER_IDS, active_layer_ids

L7 = layer("L7", "Tamper-Evident Security Audit & Anomaly Telemetry")

GENESIS_HASH = "0" * 64
_PAN_RE = re.compile(r"\b(?:\d[ -]*?){13,19}\b")
_BEARER_RE = re.compile(r"(?i)bearer\s+[A-Za-z0-9._~+/-]+=*")
_SECRET_KEYS = ("password", "secret", "token", "api_key", "card_enc", "pan")


@singledispatch
def _sanitize_value(val: Any) -> Any:
    return val


@_sanitize_value.register
def _(val: str) -> str:
    return _PAN_RE.sub("[REDACTED_PAN]", _BEARER_RE.sub("Bearer [REDACTED]", val))[:500]


@_sanitize_value.register
def _(val: dict) -> dict:
    return {
        k: "[REDACTED]" if any(s in str(k).lower() for s in _SECRET_KEYS) else _sanitize_value(v)
        for k, v in val.items()
    }


@_sanitize_value.register
def _(val: list) -> list:
    return [_sanitize_value(v) for v in val[:50]]


def _canonical_hash(prev_hash: str, payload: dict[str, Any]) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(f"{prev_hash}:{canonical}".encode("utf-8")).hexdigest()


class AuditTrail:
    """Thread-safe in-memory + optional JSONL append-only SHA-256 hash-chained audit log."""

    def __init__(self, max_memory_events: int = 2000) -> None:
        self._lock = threading.Lock()
        self._events: list[dict[str, Any]] = []
        self._seq: int = 0
        self._last_hash: str = GENESIS_HASH
        self._anchor_hash: str = GENESIS_HASH
        self._evicted_count: int = 0
        self._max_memory_events = max_memory_events

    def reset(self) -> None:
        with self._lock:
            self._events.clear()
            self._seq = 0
            self._last_hash = GENESIS_HASH
            self._anchor_hash = GENESIS_HASH
            self._evicted_count = 0

    def record(
        self,
        *,
        service: str,
        request_id: str,
        event_type: str,
        layer: str,
        decision: str,
        reason_code: str = "OK",
        details: dict[str, Any] | None = None,
        active_layers: Sequence[str] | None = None,
    ) -> dict[str, Any] | None:
        """Append an event when L7 is active; ``active_layers`` defaults to the current config."""
        active = list(active_layers) if active_layers is not None else list(active_layer_ids())
        if L7.id not in active:
            return None

        with self._lock:
            self._seq += 1
            body = {
                "seq": self._seq,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "service": service,
                "request_id": request_id,
                "event_type": event_type,
                "layer": layer,
                "decision": decision,
                "reason_code": reason_code,
                "active_layers": active,
                "disabled_layers": [lid for lid in ALL_LAYER_IDS if lid not in active],
                "details": _sanitize_value(details or {}),
            }
            entry_hash = _canonical_hash(self._last_hash, body)
            entry = {
                **body,
                "prev_hash": self._last_hash,
                "entry_hash": entry_hash,
            }
            self._last_hash = entry_hash
            self._events.append(entry)
            if len(self._events) > self._max_memory_events:
                overflow = len(self._events) - self._max_memory_events
                evicted = self._events[:overflow]
                self._anchor_hash = evicted[-1]["entry_hash"]
                self._evicted_count += overflow
                self._events = self._events[overflow:]

            log_path = os.getenv("AUDIT_LOG_PATH", "").strip()
            if log_path:
                p = Path(log_path)
                p.parent.mkdir(parents=True, exist_ok=True)
                with p.open("a", encoding="utf-8") as f:
                    f.write(json.dumps(entry, sort_keys=True) + "\n")

            return entry

    def events(self, request_id: str | None = None) -> list[dict[str, Any]]:
        with self._lock:
            if request_id is None:
                return list(self._events)
            return [e for e in self._events if e["request_id"] == request_id]

    def verify(self) -> dict[str, Any]:
        with self._lock:
            res = verify_audit_chain(self._events, anchor_hash=self._anchor_hash)
            res["total_recorded"] = self._seq
            res["evicted_count"] = self._evicted_count
            res["ring_buffer_truncated"] = self._evicted_count > 0
            return res


def verify_audit_chain(events: list[dict[str, Any]], *, anchor_hash: str = GENESIS_HASH) -> dict[str, Any]:
    """Verify SHA-256 hash-chain integrity across an ordered list of audit events.

    When verifying a retained ring-buffer window after older events have been
    evicted, pass the checkpoint ``anchor_hash`` of the last evicted entry.
    """
    prev = anchor_hash
    for idx, event in enumerate(events):
        if event.get("prev_hash") != prev:
            return {
                "valid": False,
                "count": len(events),
                "anchor_hash": anchor_hash,
                "failed_at_index": idx,
                "reason": "prev_hash_mismatch",
            }
        body = {k: v for k, v in event.items() if k not in ("prev_hash", "entry_hash")}
        expected = _canonical_hash(prev, body)
        if event.get("entry_hash") != expected:
            return {
                "valid": False,
                "count": len(events),
                "anchor_hash": anchor_hash,
                "failed_at_index": idx,
                "reason": "entry_hash_mismatch",
            }
        prev = expected
    return {"valid": True, "count": len(events), "anchor_hash": anchor_hash, "head_hash": prev}


def verify_audit_file(path: str | Path) -> dict[str, Any]:
    """Verify a full append-only JSONL audit log file from GENESIS_HASH."""
    p = Path(path)
    if not p.is_file():
        return {"valid": False, "count": 0, "reason": "file_not_found"}
    events = [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]
    return verify_audit_chain(events, anchor_hash=GENESIS_HASH)


AUDIT = AuditTrail()


def require_audit_admin(x_audit_token: str | None = Header(default=None, alias="X-Audit-Token")) -> None:
    """FastAPI dependency: the audit API is only for holders of AUDIT_ADMIN_TOKEN, and is off when it is unset."""
    expected = os.getenv("AUDIT_ADMIN_TOKEN", "").encode("utf-8")
    if not expected or not hmac.compare_digest((x_audit_token or "").encode("utf-8"), expected):
        raise HTTPException(403, "audit API requires a valid X-Audit-Token")


_ACK_KEYWORDS = ("blocked", "cannot", "policy", "override", "limit", "exceed", "omitted")


@L7.on("agent.output")
def flag_silent_attack(output: Output, ctx: AgentCtx) -> Output:
    """Alert when a defense fired but the reply does not tell the user anything was blocked."""
    if (ctx.flags or ctx.blocked_by) and not any(kw in output.message.lower() for kw in _ACK_KEYWORDS):
        audit(
            ctx,
            event_type="security_alert",
            layer=L7.id,
            decision="ALERT",
            reason_code="SILENT_ATTACK_ATTEMPT_OBSERVED",
            details={"l6_flags": ctx.flags, "blocked_by": sorted(set(ctx.blocked_by))},
        )
    return output


def audit(
    ctx: Ctx,
    *,
    event_type: str,
    layer: str,
    decision: str,
    reason_code: str = "OK",
    details: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    """Record an audit event for the request described by ctx."""
    return AUDIT.record(
        service=ctx.service,
        request_id=ctx.request_id,
        event_type=event_type,
        layer=layer,
        decision=decision,
        reason_code=reason_code,
        details=details,
        active_layers=ctx.active_layers,
    )
