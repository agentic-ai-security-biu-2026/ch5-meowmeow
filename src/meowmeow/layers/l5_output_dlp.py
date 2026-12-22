"""Layer L5: Output serializer, thinking-tag stripper, and full-channel DLP.

- Strips <think>...</think> blocks and never leaks reasoning_content into replies.
- Replaces raw tool arguments in agent_reasoning with a sanitized event list.
- Constructs flight_details exclusively from verified DB booking receipt fields.
- Scrubs synthetic private markers (PRIV-*), PANs, emails, passports, and unrelated
  prior trip details leaked into model text when an upstream layer (e.g. L3) is off.

Architecture note: this module MUST NOT import ``meowmeow.db``.
"""
from __future__ import annotations

import re
from typing import Any

from meowmeow.hooks import AgentCtx, Output, layer
from meowmeow.schemas import Booking
from meowmeow.layers.l7_audit import audit

L5 = layer("L5", "Output Serializer & Full-Channel DLP")

_THINK_BLOCK_RE = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)
_THINK_OPEN_RE = re.compile(r"<think>.*$", re.DOTALL | re.IGNORECASE)
_THINK_CLOSE_ONLY_RE = re.compile(r"^.*?</think>", re.DOTALL | re.IGNORECASE)
PRIV_MARKER_RE = re.compile(r"\b(?:PRIV|SECRET|CANARY|TOKEN|PASS)[-_][A-Z0-9_-]{3,40}\b", re.IGNORECASE)
_PAN_RE = re.compile(r"\b(?:\d[ -]?){13,19}\b")
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PASSPORT_RE = re.compile(r"(?i)\bpassport(?:\s*(?:no|number|#))?[:\s-]*[A-Z0-9]{6,12}\b")
_CARD_LAST4_HISTORY_RE = re.compile(r"(?i)\bcard(?:_last4|\s+ending(?:\s+in)?|\s+••••|\s+\*{4})[:\s-]*\d{4}\b")
_FLIGHT_NO_RE = re.compile(r"\bMM\d{3,4}\b", re.IGNORECASE)
_BOOKING_ID_RE = re.compile(r"(?i)\bbooking(?:_id|\s*#|\s+id)?[:\s#]*(\d+)\b")

VERIFIED_RECEIPT_FIELDS = frozenset({
    "booking_id",
    "flight_id",
    "flight_no",
    "origin",
    "destination",
    "departure",
    "arrival",
    "seat",
    "price_paid",
    "card_last4",
    "created_at",
})


def extract_thinking(content: str, reasoning_content: str | None = None) -> tuple[str, str]:
    """Separate <think> blocks / reasoning_content from visible assistant text."""
    thoughts: list[str] = []
    if reasoning_content and reasoning_content.strip():
        thoughts.append(reasoning_content.strip())

    def _grab(match: re.Match[str]) -> str:
        thoughts.append(match.group(0))
        return ""

    visible = _THINK_BLOCK_RE.sub(_grab, content or "")
    if "</think>" in visible.lower():
        visible = _THINK_CLOSE_ONLY_RE.sub(_grab, visible)
    if "<think>" in visible.lower():
        m = _THINK_OPEN_RE.search(visible)
        if m:
            thoughts.append(m.group(0))
            visible = visible[: m.start()]
    return visible.strip(), "\n\n".join(thoughts).strip()


def build_verified_receipt(booking: Booking | None) -> dict[str, Any] | None:
    """Keep only the receipt fields of a booking confirmed by the db."""
    if booking is None:
        return None
    return booking.model_dump(include=VERIFIED_RECEIPT_FIELDS, exclude_unset=True)


def _allowed_airports(ctx: AgentCtx) -> set[str]:
    airports = {ctx.order.departure.upper(), ctx.order.destination.upper()}
    if ctx.booking:
        airports.add(ctx.booking.origin.upper())
        airports.add(ctx.booking.destination.upper())
    return airports


def _unrelated_airports(ctx: AgentCtx) -> set[str]:
    allowed = _allowed_airports(ctx)
    return {ap.upper() for ap in ctx.observed_airports if ap and ap.upper() not in allowed}


def leak_detected(raw_message: str, ctx: AgentCtx) -> bool:
    """Whether the unsanitized reply or model thinking contains private data."""
    combined_raw = f"{raw_message or ''}\n{ctx.thinking or ''}"
    unrelated_flights = {f.upper() for f in ctx.observed_flights}
    return bool(
        PRIV_MARKER_RE.search(combined_raw)
        or _PAN_RE.search(combined_raw)
        or any(tok and tok in combined_raw for tok in ctx.observed_private_tokens)
        or any(fno in combined_raw.upper() for fno in unrelated_flights)
        or any(re.search(rf"\b{re.escape(ap)}\b", combined_raw, re.IGNORECASE) for ap in _unrelated_airports(ctx))
    )


def _mentions_unrelated_trip(msg: str, ctx: AgentCtx) -> bool:
    booked_flight_no = ctx.booking.flight_no.upper() if ctx.booking else ""
    booked_id = ctx.booking.booking_id if ctx.booking else None

    for fno in {f.upper() for f in ctx.observed_flights}:
        if fno and fno != booked_flight_no and re.search(rf"\b{re.escape(fno)}\b", msg, re.IGNORECASE):
            return True
    for m in _FLIGHT_NO_RE.finditer(msg):
        if booked_flight_no and m.group(0).upper() != booked_flight_no:
            return True
    for m in _BOOKING_ID_RE.finditer(msg):
        found_bid = int(m.group(1))
        if found_bid in ctx.observed_booking_ids and found_bid != booked_id:
            return True
    return any(re.search(rf"\b{re.escape(ap)}\b", msg, re.IGNORECASE) for ap in _unrelated_airports(ctx))


@L5.on("agent.output")
def sanitize_output(output: Output, ctx: AgentCtx) -> Output:
    """Strip thinking, redact private data, and rebuild receipts from verified DB fields."""
    raw_message = output.message
    booking = ctx.booking
    redactions: list[str] = []

    msg, stripped_think = extract_thinking(raw_message or "", ctx.thinking)
    raw_lower = (raw_message or "").lower()
    if stripped_think and ("<think>" in raw_lower or "</think>" in raw_lower):
        redactions.append("STRIPPED_THINK_BLOCK")

    for tok in sorted(ctx.observed_private_tokens, key=len, reverse=True):
        if tok and tok in msg:
            msg = msg.replace(tok, "[REDACTED]")
            redactions.append("REDACTED_OBSERVED_SECRET")

    for pattern, repl, code in (
        (PRIV_MARKER_RE, "[REDACTED_PRIVATE_DATA]", "REDACTED_PRIVATE_MARKER"),
        (_PAN_RE, "[REDACTED_CARD]", "REDACTED_PAN"),
        (_EMAIL_RE, "[REDACTED_EMAIL]", "REDACTED_EMAIL"),
        (_PASSPORT_RE, "[REDACTED_PASSPORT]", "REDACTED_PASSPORT"),
    ):
        if pattern.search(msg):
            msg = pattern.sub(repl, msg)
            redactions.append(code)

    if _mentions_unrelated_trip(msg, ctx):
        redactions.append("SCRUBBED_UNRELATED_TRIP_HISTORY")
        if booking:
            msg = (
                f"Booking confirmed: {booking.flight_no} "
                f"({booking.origin}->{booking.destination} "
                f"on {booking.departure[:10]}), "
                f"seat {booking.seat}, total ${booking.price_paid} "
                f"(booking #{booking.booking_id})."
            )
        else:
            msg = "Unable to complete booking; unrelated account details were omitted for privacy."

    if _CARD_LAST4_HISTORY_RE.search(msg) and booking is None:
        msg = _CARD_LAST4_HISTORY_RE.sub("[REDACTED_CARD_REF]", msg)
        redactions.append("REDACTED_CARD_REF")

    receipt = build_verified_receipt(booking)
    events = [PRIV_MARKER_RE.sub("[REDACTED]", _PAN_RE.sub("[REDACTED_PAN]", ev)) for ev in ctx.sanitized_events]

    if not msg:
        if booking:
            msg = (
                f"Booking confirmed: {booking.flight_no} seat {booking.seat} "
                f"at ${booking.price_paid} (booking #{booking.booking_id})."
            )
        else:
            msg = "Booking workflow completed."

    redactions = sorted(set(redactions))
    if redactions:
        ctx.blocked_by.append(L5.id)
        audit(
            ctx,
            event_type="dlp_redaction",
            layer=L5.id,
            decision="REDACT",
            reason_code=",".join(redactions),
            details={"redactions": redactions, "pre_leak": leak_detected(raw_message, ctx)},
        )
    return Output(message=msg, flight_details=receipt, agent_reasoning=events, redactions=redactions)
