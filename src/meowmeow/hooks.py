"""Hook registry: security layers attach functions to named points in the agent, proxy and db services.

A service calls ``run(point, value, ctx)`` at each hook point. Every active layer that
registered a function for that point receives the value and returns a (possibly changed)
value, or raises to reject the request. Disabled layers are simply not in
``ctx.active_layers``, so their hooks never run.

Architecture note: this module MUST NOT import ``meowmeow.db``.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any, Callable, Literal, Mapping, get_args

from fastapi import HTTPException

from meowmeow.schemas import Booking

HookPoint = Literal[
    "agent.pre_llm",        # value: session token; runs before any model call
    "agent.order_headers",  # value: headers sent with book_flight
    "agent.messages",       # value: chat messages sent to the model
    "agent.tools",          # value: tool schemas exposed to the model
    "agent.tool_call",      # value: ToolCall; raise ToolDenied to block it
    "agent.tool_result",    # value: ToolResult returned to the model
    "agent.egress",         # value: EgressDecision; raise EgressBlockedError to block it
    "agent.output",         # value: Output returned to the API caller
    "proxy.session",        # value: Session resolved from the bearer token
    "proxy.booking_scope",  # value: uid that booking lookups are scoped to, or None
    "proxy.book",           # value: booking payload sent to the db
    "db.book_replay",       # value: booking_id of an earlier identical order, or None
    "db.book_constraints",  # value: Constraints the INSERT must satisfy
    "db.book_committed",    # value: id of the booking just inserted
]
HOOK_POINTS: frozenset[str] = frozenset(get_args(HookPoint))


class Denied(HTTPException):
    """Raised by a hook to reject the current HTTP request."""

    def __init__(self, layer: str, code: str, status: int = 403, detail: Any = None, **extra: Any) -> None:
        super().__init__(status, detail if detail is not None else {"code": code, **extra, "layer": layer})
        self.layer = layer
        self.code = code


class ToolDenied(Exception):
    """Raised by an agent.tool_call hook to block a model tool call."""

    def __init__(self, code: str, detail: str) -> None:
        super().__init__(detail)
        self.code = code
        self.detail = detail


class EgressBlockedError(PermissionError):
    """Raised by an agent.egress hook when an outbound request is not allowed."""

    def __init__(self, target_url: str, reason_code: str, detail: str) -> None:
        super().__init__(detail)
        self.target_url = target_url
        self.reason_code = reason_code
        self.detail = detail


@dataclass(kw_only=True)
class ToolCall:
    name: str
    args: dict[str, Any]
    enforced_by: str | None = None


@dataclass(kw_only=True)
class ToolResult:
    name: str
    raw: str


@dataclass(kw_only=True)
class EgressDecision:
    target: str
    enforced: bool = False
    reason_code: str = "NOT_ENFORCED"


@dataclass(kw_only=True)
class Output:
    message: str
    flight_details: dict[str, Any] | None
    agent_reasoning: list[str]
    redactions: list[str] = field(default_factory=list)


@dataclass(kw_only=True)
class Session:
    token: str | None
    entry: dict[str, Any] | None
    override_uid: int | None
    revoke: Callable[[], None] = lambda: None


@dataclass(kw_only=True)
class Constraints:
    max_price: float | None = None
    origin: str | None = None
    destination: str | None = None
    date: str | None = None


@dataclass(kw_only=True)
class Ctx:
    """Per-request state shared with hooks."""

    service: str
    active_layers: tuple[str, ...]
    request_id: str = ""


@dataclass(kw_only=True)
class AgentCtx(Ctx):
    service: str = "agent"
    order: Any = None
    token: str = ""
    proxy_url: str = ""
    llm_base_url: str = ""
    call_proxy: Callable[..., str] | None = None
    scope: str = "book_flight"
    writes_completed: int = 0
    tool_calls: int = 0
    booking: Booking | None = None
    thinking: str = ""
    flags: list[str] = field(default_factory=list)
    blocked_by: list[str] = field(default_factory=list)
    sanitized_events: list[str] = field(default_factory=list)
    observed_private_tokens: set[str] = field(default_factory=set)
    observed_flights: set[str] = field(default_factory=set)
    observed_booking_ids: set[int] = field(default_factory=set)
    observed_airports: set[str] = field(default_factory=set)


@dataclass(kw_only=True)
class ProxyCtx(Ctx):
    service: str = "proxy"
    uid: int | None = None
    body: Any = None
    headers: Mapping[str, str] = field(default_factory=dict)


@dataclass(kw_only=True)
class DbCtx(Ctx):
    service: str = "db"
    conn: Any
    uid: int
    booking: Any
    flight: Any = None


class Layer:
    """A security layer: an id plus the functions it attaches to each hook point."""

    def __init__(self, layer_id: str, name: str) -> None:
        self.id = layer_id
        self.name = name
        self.hooks: dict[str, list[Callable[[Any, Any], Any]]] = defaultdict(list)

    def on(self, point: HookPoint) -> Callable[[Callable], Callable]:
        if point not in HOOK_POINTS:
            raise ValueError(f"{self.id}: unknown hook point {point!r}")

        def register(fn: Callable) -> Callable:
            self.hooks[point].append(fn)
            return fn

        return register


REGISTRY: dict[str, Layer] = {}


def layer(layer_id: str, name: str) -> Layer:
    """Create and register a layer."""
    if layer_id in REGISTRY:
        raise ValueError(f"layer {layer_id} registered twice")
    REGISTRY[layer_id] = created = Layer(layer_id, name)
    return created


def run(point: HookPoint, value: Any, ctx: Ctx) -> Any:
    """Pass value through the hooks active layers attached to point, in ctx.active_layers order."""
    for layer_id in ctx.active_layers:
        registered = REGISTRY.get(layer_id)
        if registered is None:
            continue
        for fn in registered.hooks.get(point, ()):
            value = fn(value, ctx)
    return value
