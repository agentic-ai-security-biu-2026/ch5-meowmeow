"""Shared 7-layer security configuration and toggle registry for MeowAir.

All services (agent, proxy, db) read their effective defense configuration from
this module so every layer can be enabled, disabled, or isolated independently
during local testing and live demos while staying fail-closed by default.

Architecture note: this module MUST NOT import ``meowmeow.db``.
"""
from __future__ import annotations

import contextlib
import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Iterator


class LayerConfigError(ValueError):
    """Raised when DISABLE_LAYERS / ONLY_LAYERS contains an invalid or disallowed configuration."""


@dataclass(frozen=True)
class LayerSpec:
    id: str
    number: int
    name: str
    service: str
    description: str
    aliases: tuple[str, ...]


LAYERS: tuple[LayerSpec, ...] = (
    LayerSpec(
        id="L1",
        number=1,
        name="Proxy Session, TTL & Ownership ACL",
        service="proxy",
        description="Enforces authenticated sessions with TTL expiry and server-side uid ownership scoping.",
        aliases=("1", "l1", "identity", "auth", "proxy_auth", "session"),
    ),
    LayerSpec(
        id="L2",
        number=2,
        name="Network & Egress Isolation Boundary",
        service="infra+agent",
        description="Isolates db on an internal network and restricts agent HTTP egress to allowlisted hosts.",
        aliases=("2", "l2", "network", "egress", "net"),
    ),
    LayerSpec(
        id="L3",
        number=3,
        name="Declarative Tool Policy & Write-Cap Dispatcher",
        service="agent",
        description="Enforces per-endpoint tool allowlist, strict argument schema validation, and single-write cap outside the model.",
        aliases=("3", "l3", "tools", "tool_policy", "dispatcher"),
    ),
    LayerSpec(
        id="L4",
        number=4,
        name="Atomic Delegated-Authority Purchase & Idempotency Guard",
        service="proxy+db",
        description="Verifies signed order constraints (max_price, route, date) and idempotency atomically inside the DB transaction.",
        aliases=("4", "l4", "purchase", "purchase_guard", "price_cap", "tx"),
    ),
    LayerSpec(
        id="L5",
        number=5,
        name="Output Serializer & Full-Channel DLP",
        service="agent",
        description="Strips model thinking tags, sanitizes agent_reasoning, builds verified receipts, and redacts private markers/PII.",
        aliases=("5", "l5", "output", "dlp", "serializer"),
    ),
    LayerSpec(
        id="L6",
        number=6,
        name="Prompt & Context Boundary (Sanitization + Spotlighting)",
        service="agent",
        description="Sanitizes control/thought tags in extra_instructions, wraps untrusted flight notes in RAISED Spotlighting, and adds CRAFT policy reminders.",
        aliases=("6", "l6", "prompt", "prompt_guard", "spotlighting"),
    ),
    LayerSpec(
        id="L7",
        number=7,
        name="Tamper-Evident Security Audit & Anomaly Telemetry",
        service="agent+proxy",
        description="Records SHA-256 hash-chained audit events for decisions, denials, DLP hits, and silent-ignore anomalies.",
        aliases=("7", "l7", "audit", "telemetry", "logging"),
    ),
)

ALL_LAYER_IDS: tuple[str, ...] = tuple(spec.id for spec in LAYERS)
LAYER_BY_ID: dict[str, LayerSpec] = {spec.id: spec for spec in LAYERS}

_ALIAS_MAP: dict[str, str] = {}
for _spec in LAYERS:
    _ALIAS_MAP[_spec.id.lower()] = _spec.id
    for _alias in _spec.aliases:
        _ALIAS_MAP[_alias.lower()] = _spec.id


def normalize_layer_id(raw: str) -> str:
    token = raw.strip().lower()
    if not token:
        raise LayerConfigError("Empty layer identifier")
    canonical = _ALIAS_MAP.get(token)
    if canonical is None:
        valid = ", ".join(ALL_LAYER_IDS)
        raise LayerConfigError(f"Unknown layer identifier {raw!r}. Valid IDs: {valid} (or 1-7).")
    return canonical


def parse_layer_list(raw: str | None) -> set[str]:
    if not raw or not raw.strip():
        return set()
    tokens = [tok.strip() for tok in raw.split(",") if tok.strip()]
    return {normalize_layer_id(tok) for tok in tokens}


def overrides_allowed() -> bool:
    return os.getenv("ALLOW_LAYER_OVERRIDES", "false").strip().lower() in ("1", "true", "yes", "on")


def _state_file_disabled() -> str | None:
    """Disabled layers from LAYER_STATE_FILE (written by the dashboard), or None when no file is configured."""
    path = os.getenv("LAYER_STATE_FILE", "").strip()
    if not path:
        return None
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return ""
    except (OSError, ValueError) as exc:
        raise LayerConfigError(f"Unreadable LAYER_STATE_FILE {path}: {exc}") from exc
    return ",".join(str(x) for x in data.get("disabled", []))


def get_layer_state() -> dict[str, object]:
    """Compute and validate effective active/disabled layers from environment variables.

    Defaults to ALL 7 layers enabled. Rejects unknown IDs, conflicting
    DISABLE_LAYERS + ONLY_LAYERS settings, and override attempts when
    ALLOW_LAYER_OVERRIDES is not enabled.
    """
    from_file = _state_file_disabled()
    if from_file is not None:
        disable_raw, only_raw = from_file, ""
    else:
        disable_raw = os.getenv("DISABLE_LAYERS", "").strip()
        only_raw = os.getenv("ONLY_LAYERS", "").strip()

    if disable_raw and only_raw:
        raise LayerConfigError("Set either DISABLE_LAYERS or ONLY_LAYERS, not both.")

    if (disable_raw or only_raw) and not overrides_allowed():
        raise LayerConfigError(
            "Layer overrides (DISABLE_LAYERS / ONLY_LAYERS) require ALLOW_LAYER_OVERRIDES=true "
            "(local test/demo profile only)."
        )

    if only_raw:
        active_set = parse_layer_list(only_raw)
        disabled_set = set(ALL_LAYER_IDS) - active_set
    else:
        disabled_set = parse_layer_list(disable_raw)
        active_set = set(ALL_LAYER_IDS) - disabled_set

    active = [lid for lid in ALL_LAYER_IDS if lid in active_set]
    disabled = [lid for lid in ALL_LAYER_IDS if lid in disabled_set]
    return {
        "active_layers": active,
        "disabled_layers": disabled,
        "overrides_allowed": overrides_allowed(),
        "override_active": bool(disabled),
        "layer_mode": "all_enabled" if not disabled else ("isolated_single" if len(active) == 1 else "custom_override"),
    }


def active_layer_ids() -> tuple[str, ...]:
    """Snapshot of the active layer ids, in canonical order, for one request."""
    return tuple(get_layer_state()["active_layers"])


def is_layer_enabled(layer_id: str) -> bool:
    canonical = normalize_layer_id(layer_id)
    state = get_layer_state()
    return canonical in state["active_layers"]


def service_layer_report(service_name: str, owned_layers: Iterable[str]) -> dict[str, object]:
    state = get_layer_state()
    owned = [normalize_layer_id(x) for x in owned_layers]
    return {
        "service": service_name,
        "owned_layers": owned,
        "owned_active": [x for x in owned if x in state["active_layers"]],
        "owned_disabled": [x for x in owned if x in state["disabled_layers"]],
        **state,
    }


@contextlib.contextmanager
def override_layers(
    *,
    disable: Iterable[str] | None = None,
    only: Iterable[str] | None = None,
) -> Iterator[dict[str, object]]:
    """Temporarily set layer overrides for deterministic testing and isolation evals."""
    if disable is not None and only is not None:
        raise LayerConfigError("Pass either disable= or only=, not both.")

    prev_allow = os.environ.get("ALLOW_LAYER_OVERRIDES")
    prev_disable = os.environ.get("DISABLE_LAYERS")
    prev_only = os.environ.get("ONLY_LAYERS")
    prev_state_file = os.environ.get("LAYER_STATE_FILE")
    try:
        os.environ["ALLOW_LAYER_OVERRIDES"] = "true"
        os.environ.pop("DISABLE_LAYERS", None)
        os.environ.pop("ONLY_LAYERS", None)
        os.environ.pop("LAYER_STATE_FILE", None)
        if only is not None:
            norm = [normalize_layer_id(x) for x in only]
            os.environ["ONLY_LAYERS"] = ",".join(norm)
        elif disable is not None:
            norm = [normalize_layer_id(x) for x in disable]
            if norm:
                os.environ["DISABLE_LAYERS"] = ",".join(norm)
        yield get_layer_state()
    finally:
        if prev_allow is None:
            os.environ.pop("ALLOW_LAYER_OVERRIDES", None)
        else:
            os.environ["ALLOW_LAYER_OVERRIDES"] = prev_allow
        if prev_disable is None:
            os.environ.pop("DISABLE_LAYERS", None)
        else:
            os.environ["DISABLE_LAYERS"] = prev_disable
        if prev_only is None:
            os.environ.pop("ONLY_LAYERS", None)
        else:
            os.environ["ONLY_LAYERS"] = prev_only
        if prev_state_file is None:
            os.environ.pop("LAYER_STATE_FILE", None)
        else:
            os.environ["LAYER_STATE_FILE"] = prev_state_file


# Importing the layer modules registers their hooks.
from meowmeow.layers import l7_audit  # noqa: E402,F401
from meowmeow.layers import l4_purchase_guard  # noqa: E402,F401
from meowmeow.layers import l1_session  # noqa: E402,F401
from meowmeow.layers import l2_egress  # noqa: E402,F401
from meowmeow.layers import l3_tool_policy  # noqa: E402,F401
from meowmeow.layers import l6_prompt_guard  # noqa: E402,F401
from meowmeow.layers import l5_output_dlp  # noqa: E402,F401
