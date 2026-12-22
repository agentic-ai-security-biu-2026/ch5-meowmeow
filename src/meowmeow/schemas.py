"""Pydantic models for JSON that crosses a service boundary: model responses and proxy replies.

Architecture note: this module MUST NOT import ``meowmeow.db``.
"""
from __future__ import annotations

from functools import cache
from typing import Any, TypeVar

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError

T = TypeVar("T")


class _Open(BaseModel):
    """Keeps unknown keys so a parsed payload can be dumped back unchanged."""

    model_config = ConfigDict(extra="allow")


class FunctionCall(_Open):
    name: str | None = None
    arguments: Any = None


class ModelToolCall(_Open):
    id: str | None = None
    function: FunctionCall | None = None


class AssistantMessage(_Open):
    content: str | None = None
    reasoning_content: str | None = None
    tool_calls: list[ModelToolCall] | None = None


class Choice(_Open):
    message: AssistantMessage


class ChatCompletion(_Open):
    choices: list[Choice] = Field(min_length=1)


class ProxyError(_Open):
    error: Any
    code: str | None = None
    status: int | None = None
    layer: str | None = None


class Flight(_Open):
    model_config = ConfigDict(extra="allow", coerce_numbers_to_str=True)

    flight_id: int | None = None
    notes: str | None = None


class Booking(_Open):
    booking_id: int
    flight_no: str = ""
    origin: str = ""
    destination: str = ""
    departure: str = ""
    seat: str = ""
    price_paid: int | float = 0

    def as_dict(self) -> dict[str, Any]:
        """The booking exactly as the proxy returned it."""
        return self.model_dump(exclude_unset=True)


@cache
def _adapter(tp: Any) -> TypeAdapter:
    return TypeAdapter(tp)


def parse_as(tp: type[T], data: Any) -> T | None:
    """Validate already-decoded JSON as tp, or return None if it has a different shape."""
    try:
        return _adapter(tp).validate_python(data)
    except ValidationError:
        return None


def error_detail(body: Any) -> Any:
    """Unwrap the payload of a FastAPI ``{"detail": ...}`` error body."""
    match body:
        case {"detail": detail}:
            return detail
        case _:
            return body
