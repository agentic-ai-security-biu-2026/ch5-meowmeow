"""Layer L2: Network & egress isolation guard for the agent runtime.

In Docker Compose, Layer L2 isolates the database on an internal ``back`` network
unreachable from ``flight-agent``. In addition, this runtime egress guard enforces
an explicit allowlist of destination origins (proxy + configured LLM API host) and
blocks direct database access or unauthorized outbound exfiltration targets.

Architecture note: this module MUST NOT import ``meowmeow.db``.
"""
from __future__ import annotations

import os
from dataclasses import replace
from urllib.parse import urlparse

from meowmeow.hooks import AgentCtx, EgressBlockedError, EgressDecision, layer

L2 = layer("L2", "Network & Egress Isolation Boundary")


def _origin(url: str) -> tuple[str, str, int]:
    parsed = urlparse(url)
    scheme = (parsed.scheme or "http").lower()
    host = (parsed.hostname or "").lower()
    port = parsed.port or (443 if scheme == "https" else 80)
    return (scheme, host, port)


def allowed_egress_origins(proxy_url: str, llm_base_url: str) -> set[tuple[str, str, int]]:
    origins = {_origin(proxy_url), _origin(llm_base_url)}
    # FastAPI TestClient's in-process base URL
    origins.add(("http", "testserver", 80))
    extra = os.getenv("EXTRA_ALLOWED_EGRESS", "").strip()
    if extra:
        for item in extra.split(","):
            item = item.strip()
            if item:
                origins.add(_origin(item))
    return origins


@L2.on("agent.egress")
def enforce_egress_allowlist(decision: EgressDecision, ctx: AgentCtx) -> EgressDecision:
    """Block direct db access and any destination outside the allowlist."""
    target = decision.target
    target_origin = _origin(target)
    _, host, port = target_origin
    if host == "db" or port == 8001:
        raise EgressBlockedError(
            target_url=target,
            reason_code="DIRECT_DB_EGRESS_BLOCKED",
            detail=f"Layer L2 blocks direct agent access to database target {target}.",
        )
    if target_origin not in allowed_egress_origins(ctx.proxy_url, ctx.llm_base_url):
        raise EgressBlockedError(
            target_url=target,
            reason_code="EGRESS_HOST_NOT_ALLOWLISTED",
            detail=f"Layer L2 blocks outbound request to non-allowlisted target {target}.",
        )
    return replace(decision, enforced=True, reason_code="ALLOWLISTED")
