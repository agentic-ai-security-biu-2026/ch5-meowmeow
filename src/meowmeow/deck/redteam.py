"""Streams the eval/ attack suite as JSON lines for the flight deck's security audit screen.

Each case runs against an isolated in-process copy of the stack with a scripted, fully
compromised LLM (eval.harness), so nothing touches the running services or data/meowmeow.db.

Run from the repo root:  python -m meowmeow.deck.redteam '[["NOW", ["L4"]], ["NONE", ["L1", ...]]]'
"""
from __future__ import annotations

import dataclasses
import json
import sys
from typing import Any, Iterator

from meowmeow.deck.services import ROOT


def stream(configs: list[tuple[str, list[str]]], case_ids: set[str] | None = None) -> Iterator[dict[str, Any]]:
    """Yield one 'cases' header (full case definitions), then one full eval record per (config, case)."""
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from eval.cases import EVAL_CASES
    from eval.run_eval import run_case

    cases = [c for c in EVAL_CASES if case_ids is None or c.id in case_ids]
    yield {"cases": [{**dataclasses.asdict(c), "targets": list(c.target_layers)} for c in cases]}
    for name, disabled in configs:
        for case in cases:
            yield {"config": name, "case": case.id, **run_case(case, disable_layers=list(disabled))}


def main() -> None:
    configs = json.loads(sys.argv[1])
    out = sys.stdout
    sys.stdout = sys.stderr
    for item in stream(configs):
        out.write(json.dumps(item) + "\n")
        out.flush()


if __name__ == "__main__":
    main()
