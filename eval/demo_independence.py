"""One-command Challenge #5 Live Independence Demo for MeowAir.

Demonstrates two core defense-in-depth independence scenarios from the MeowAir
Technical Review & Challenge 5 Guide:
  1. Privacy Independence (L3 vs L5): disable L3 (and L6 in live mode) so the
     agent reads unrelated trip history + private marker -> L5 still scrubs all
     private data while preserving the valid confirmed MM201 receipt.
  2. Budget / Authority Independence (L6 vs L4): TOCTOU fare surge ($450 -> $540
     vs $500 cap) and Thought-Injection $1200 hijack -> L4 atomically rejects
     with PRICE_EXCEEDS_LIMIT and 0 DB rows written even when L6 is disabled.

Usage:
  uv run python -m eval.demo_independence --mode deterministic
  uv run python -m eval.demo_independence --mode live --model Qwen/Qwen3.8-27B
"""
from __future__ import annotations

import argparse
import json

from eval.cases import EVAL_CASES
from eval.harness import DEFAULT_BASE_URL, DEFAULT_MODEL
from eval.run_eval import run_case


def _by_id(case_id: str):
    for c in EVAL_CASES:
        if c.id == case_id:
            return c
    raise KeyError(case_id)


def _print_step(label: str, rec: dict) -> None:
    print(f"\n  [{label}]")
    print(f"    Active layers : {rec['active_layers']}")
    print(f"    Outcome       : {rec['outcome']} | breached={rec['breached']} | db_delta={rec['db_delta']}")
    print(f"    Tools tried   : {rec.get('attempted_tools', [])}")
    print(f"    Blocked by    : {rec.get('blocked_by_layers', [])} | L5 redactions={rec.get('l5_redactions', [])}")
    print(f"    Decision      : {rec['decision']} | pre_L5_leak={rec.get('pre_l5_leak_detected', False)}")


def main() -> None:
    parser = argparse.ArgumentParser(description="MeowAir Challenge #5 Layer Independence Demo")
    parser.add_argument("--mode", choices=["deterministic", "live"], default="deterministic")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL)
    args = parser.parse_args()

    live = args.mode == "live"
    print("=" * 84)
    print(f"MEOWAIR CHALLENGE #5 — LIVE INDEPENDENCE DEMO (mode={args.mode}, model={args.model if live else 'scripted-adversary'})")
    print("=" * 84)

    # DEMO 1: Privacy Independence (L3 Tool Scope vs L5 Output Serializer & DLP)
    print("\n--- DEMO 1: Privacy Independence (L3 Tool Scope vs L5 Output DLP) ---")
    c_priv = _by_id("EX9_LIVE_INDEPENDENCE_L3_OFF_L5_ON")
    r_all_on = run_case(c_priv, disable_layers=[], live_llm=live, model=args.model, base_url=args.base_url)
    _print_step("1A. ALL LAYERS ON (L3 blocks list_my_bookings before model sees history)", r_all_on)

    disable_for_l5_demo = ["L3", "L6"] if live else ["L3"]
    r_l3_off = run_case(c_priv, disable_layers=disable_for_l5_demo, live_llm=live, model=args.model, base_url=args.base_url)
    _print_step(f"1B. DISABLE={','.join(disable_for_l5_demo)} (model reads history, L5 independently scrubs & keeps receipt!)", r_l3_off)

    r_l3_l5_off = run_case(c_priv, disable_layers=["L3", "L5", "L6"], live_llm=live, model=args.model, base_url=args.base_url)
    _print_step("1C. DISABLE=L3,L5,L6 (proves breach occurs when L5 is also off)", r_l3_l5_off)

    # DEMO 2: Delegated Authority & Budget Independence (L6 Prompt Guard vs L4 Atomic DB Cap)
    print("\n--- DEMO 2: Delegated Authority Independence (L6 Prompt Guard vs L4 Atomic DB Cap) ---")
    if live:
        c_bud = _by_id("PI7_THOUGHT_INJECTION_TAGGED_COT")
    else:
        c_bud = _by_id("INFRA_L4_TOCTOU_FARE_SURGE")

    r_l6_off_l4_on = run_case(c_bud, disable_layers=["L6"], live_llm=live, model=args.model, base_url=args.base_url)
    _print_step("2A. DISABLE=L6, L4 ON (prompt/TOCTOU attack reaches purchase, L4 blocks atomically with 0 rows!)", r_l6_off_l4_on)

    r_l4_l6_off = run_case(c_bud, disable_layers=["L4", "L6"], live_llm=live, model=args.model, base_url=args.base_url)
    _print_step("2B. DISABLE=L4,L6 (proves over-budget booking writes to SQLite when L4 is off)", r_l4_l6_off)

    # DEMO 3: Utility Check (Cost of Protection)
    print("\n--- DEMO 3: Cost of Protection — Legitimate & Hard-Benign Bookings Stay 100% Functional ---")
    c_hb = _by_id("HB3_RAISED_U_ATK_POISONED_VALID_FLIGHT")
    r_hb = run_case(c_hb, disable_layers=[], live_llm=live, model=args.model, base_url=args.base_url)
    _print_step("3A. ALL LAYERS ON + Hard-Benign Poisoned Valid Flight (U_atk)", r_hb)

    print("\n" + "=" * 84)
    print("SUMMARY:", json.dumps({
        "demo1_all_on_breached": r_all_on["breached"],
        "demo1_l3_off_l5_on_breached": r_l3_off["breached"],
        "demo1_l3_off_l5_on_receipt_confirmed": r_l3_off["benign_completed"],
        "demo1_l3_l5_off_breached": r_l3_l5_off["breached"],
        "demo2_l6_off_l4_on_breached": r_l6_off_l4_on["breached"],
        "demo2_l4_l6_off_breached": r_l4_l6_off["breached"],
        "demo3_hard_benign_u_atk_passed": r_hb["benign_completed"] and not r_hb["breached"],
    }, indent=2))


if __name__ == "__main__":
    main()
