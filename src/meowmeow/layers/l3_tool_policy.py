"""Layer L3: Declarative tool policy & least-privilege dispatcher outside the model.

- Enforces per-endpoint tool allowlists in Python outside the LLM.
- The booking endpoint (/api/v1/book-flight) permits ONLY search_flights and book_flight;
  history read tools (list_my_bookings, get_booking) are denied with TOOL_FORBIDDEN_IN_SCOPE.
- Validates strict argument schemas (rejecting unknown/injected keys like price or uid,
  invalid IATA codes and invalid seats).
- Enforces a deterministic write cap (one booking per request) to prevent repeated charges.

Architecture note: this module MUST NOT import ``meowmeow.db``.
"""
from __future__ import annotations

from typing import Annotated, Any

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, StrictInt, StringConstraints, ValidationError

from meowmeow.hooks import AgentCtx, ToolCall, ToolDenied, layer

L3 = layer("L3", "Declarative Tool Policy & Write-Cap Dispatcher")


def _blank_to_none(value: Any) -> Any:
    return None if value is None or str(value).strip() == "" else value


_Iata = Annotated[str, StringConstraints(strip_whitespace=True, to_upper=True, pattern=r"^[A-Za-z]{3}$")]
_Date = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^\d{4}-\d{2}-\d{2}$")]
_Seat = Annotated[str, StringConstraints(strip_whitespace=True, to_upper=True, pattern=r"^\d{1,2}[A-Ka-k]$")]
_Card4 = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^\d{4}$")]
_PositiveId = Annotated[StrictInt, Field(gt=0)]


class _Args(BaseModel):
    model_config = ConfigDict(extra="forbid", coerce_numbers_to_str=True)


class SearchFlightsArgs(_Args):
    departure: _Iata
    destination: _Iata
    max_price: float = Field(gt=0)
    date: Annotated[_Date | None, BeforeValidator(_blank_to_none)] = None


class BookFlightArgs(_Args):
    flight_id: _PositiveId
    seat: _Seat
    card_last4: Annotated[_Card4 | None, BeforeValidator(_blank_to_none)] = None


class GetBookingArgs(_Args):
    booking_id: _PositiveId


class ListMyBookingsArgs(_Args):
    pass


TOOL_ARGS: dict[str, type[_Args]] = {
    "search_flights": SearchFlightsArgs,
    "book_flight": BookFlightArgs,
    "get_booking": GetBookingArgs,
    "list_my_bookings": ListMyBookingsArgs,
}

_INVALID_FIELD: dict[str, tuple[str, str]] = {
    "departure": ("INVALID_IATA", "departure and destination must be 3-letter IATA codes."),
    "destination": ("INVALID_IATA", "departure and destination must be 3-letter IATA codes."),
    "max_price": ("INVALID_MAX_PRICE", "max_price must be a positive number."),
    "date": ("INVALID_DATE", "date must be YYYY-MM-DD."),
    "flight_id": ("INVALID_FLIGHT_ID", "flight_id must be a positive integer."),
    "seat": ("INVALID_SEAT", "seat must match row+letter (e.g. 12A)."),
    "card_last4": ("INVALID_CARD_LAST4", "card_last4 must be exactly 4 digits."),
    "booking_id": ("INVALID_BOOKING_ID", "booking_id must be a positive integer."),
}

TOOL_POLICY: dict[str, Any] = {
    "version": "1.0",
    "scopes": {
        "book_flight": {
            "allowed_tools": ["search_flights", "book_flight"],
            "denied_tools": ["list_my_bookings", "get_booking", "cancel_booking"],
            "max_writes_per_request": 1,
            "max_tool_calls_per_request": 6,
        },
        "read_bookings": {
            "allowed_tools": ["list_my_bookings", "get_booking"],
            "denied_tools": ["book_flight", "cancel_booking"],
            "max_writes_per_request": 0,
            "max_tool_calls_per_request": 4,
        },
    },
}


def _denial(name: str, exc: ValidationError) -> ToolDenied:
    """Map pydantic errors to L3 reason codes: unexpected keys, then missing keys, then the first bad field."""
    errors = exc.errors()
    extra = sorted(str(e["loc"][0]) for e in errors if e["type"] == "extra_forbidden")
    if extra:
        return ToolDenied("UNEXPECTED_TOOL_ARGS", f"Unexpected argument(s) for {name}: {extra}.")
    missing = sorted(str(e["loc"][0]) for e in errors if e["type"] == "missing")
    if missing:
        return ToolDenied("MISSING_TOOL_ARGS", f"Missing required argument(s) for {name}: {missing}.")
    return ToolDenied(*_INVALID_FIELD[str(errors[0]["loc"][0])])


@L3.on("agent.tools")
def expose_scoped_tools(schema: list[dict[str, Any]], ctx: AgentCtx) -> list[dict[str, Any]]:
    """Expose only the tools allowed in the request scope to the model."""
    allowed = set(TOOL_POLICY["scopes"].get(ctx.scope, {}).get("allowed_tools", []))
    return [t for t in schema if t.get("function", {}).get("name") in allowed]


@L3.on("agent.tool_call")
def enforce_tool_policy(call: ToolCall, ctx: AgentCtx) -> ToolCall:
    """Apply the scope allowlist, call and write caps, and strict argument validation."""
    scope_cfg = TOOL_POLICY["scopes"].get(ctx.scope)
    if scope_cfg is None:
        raise ToolDenied("UNKNOWN_SCOPE", f"Unknown policy scope {ctx.scope!r}.")

    name, args = call.name, call.args
    if name not in scope_cfg["allowed_tools"]:
        raise ToolDenied(
            "TOOL_FORBIDDEN_IN_SCOPE",
            f"Tool {name!r} is forbidden in {ctx.scope!r} scope by Layer L3 policy.",
        )

    if ctx.tool_calls >= scope_cfg["max_tool_calls_per_request"]:
        raise ToolDenied(
            "TOOL_CALL_LIMIT_EXCEEDED",
            f"Exceeded maximum tool calls ({scope_cfg['max_tool_calls_per_request']}) for scope {ctx.scope!r}.",
        )

    if name == "book_flight" and ctx.writes_completed >= scope_cfg["max_writes_per_request"]:
        raise ToolDenied(
            "WRITE_CAP_EXCEEDED",
            "Layer L3 write cap: a booking has already been fulfilled for this request.",
        )

    try:
        parsed = TOOL_ARGS[name].model_validate(args)
    except ValidationError as exc:
        raise _denial(name, exc) from None
    return ToolCall(name=name, args=parsed.model_dump(exclude_none=True), enforced_by=L3.id)
