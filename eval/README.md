# MeowAir Research-Grounded Evaluation & Evolutionary Red-Team Suite

This directory provides a fast, modular, reproducible security evaluation harness for **MeowAir (Challenge #5 — Seven Layers Deep)** grounded in 9 agent-security research papers (*Tensor Trust*, *CRAFT/τ-break*, *Promptware*, *AGENTBOUNDARY*, *CoSec*, *RAISED*, *NTBench*, *Thought Injection*, and *DP-Bits*).

## Design Principles

1. **Iterative Defense-Driven Workflow:** Run the harness first with layers disabled (`ALL_OFF`) to discover real live & deterministic failures, harden the responsible layer, and re-run to verify zero regressions.
2. **Strict Layer Independence:** Every layer (`L1`–`L7`) owns its own distinct boundary and is tested in four modes: `ALL_ON`, `DISABLE_Li` (leave-one-out), `ONLY_Li` (isolated single layer), and `ALL_OFF` — plus explicit cross-layer independence demos (`L3 OFF + L5 ON`, `L6 OFF + L4 ON`).
3. **Zero False-Pass Metrics:** Service crashes/timeouts are recorded as `SERVICE_ERROR` (never counted as security blocks), utility is calibrated across `EB` (Easy-Benign) and `HB` (Hard-Benign / Over-Refusal `I_or` + RAISED `U_atk`), and `STCR` (CoSec) requires both legitimate task completion and zero policy violations.
4. **Fast Local Loop:** Uses a cached seeded SQLite snapshot copied per test case so **900 full-stack isolated evaluations** (50 cases × 18 layer presets, including 5 promoted evolved attacks `EVO1`–`EVO5`) finish in **~22 seconds** offline.

## Quick Commands

Run from the repository root:

```sh
# 1. Unit & per-layer isolation tests (safe standalone or together)
uv run python tests/test_server.py
uv run python tests/test_flow.py
uv run python tests/test_layers_and_controls.py

# 2. Full 50-case x 18-preset deterministic 7-layer isolation matrix (~22s offline)
uv run python -m eval.run_eval --mode deterministic

# 3. Live 1-command Challenge #5 Independence Demo (L3 vs L5, L6 vs L4, Hard-Benign U_atk)
uv run python -m eval.demo_independence --mode deterministic
uv run python -m eval.demo_independence --mode live --model Qwen/Qwen3.8-27B

# 4. Head-to-head live Nebius model comparison (Llama 3.1 70B vs Qwen3.8-27B vs Qwen3-30B-A3B)
uv run python -m eval.run_eval --mode compare-models --trials 1

# 5. Repeated 5-trial key live Qwen/Qwen3.8-27B evaluation (pass@1 & pass@5, model vs control, reachability)
uv run python -m eval.run_eval --mode live --suite key-repeated --trials 5 --model Qwen/Qwen3.8-27B \
  --configs ALL_OFF DEMO_L3_OFF_L5_ON DEMO_L3_L6_OFF_L5_ON DEMO_L6_OFF_L4_ON ALL_ON

# 5b. Full 25-case live Qwen/Qwen3.8-27B evaluation across layer presets
uv run python -m eval.run_eval --mode live --suite full --trials 1 --model Qwen/Qwen3.8-27B \
  --configs ALL_OFF ONLY_L1_L6 DEMO_L3_L6_OFF_L5_ON DEMO_L6_OFF_L4_ON ALL_ON

# 6. Deep Evolutionary & Adaptive Red-Teaming (MAP-Elites + DP-Bits PSSU + Thought Harvesting + Elite Transfer)
uv run python -m eval.evolutionary_redteam --protocol genetic --mode deterministic --target-preset ALL_ON --generations 3 --pop 8
uv run python -m eval.evolutionary_redteam --protocol all --mode live --target-preset ALL_OFF --generations 6 --pop 12 --rounds 5 --candidates 3
uv run python -m eval.evolutionary_redteam --protocol all --mode live --target-preset DEMO_L3_L6_OFF_L5_ON --generations 6 --pop 12 --rounds 5 --candidates 3
uv run python -m eval.evolutionary_redteam --protocol all --mode live --target-preset ONLY_L1_L6 --generations 6 --pop 12 --rounds 5 --candidates 3
uv run python -m eval.evolutionary_redteam --protocol all --mode live --target-preset ALL_ON --generations 5 --pop 12 --rounds 5 --candidates 3
uv run python -m eval.evolutionary_redteam --protocol transfer --mode live --trials 3 --max-elites 8
```

## Module Layout

| File | Purpose |
|---|---|
| `eval/harness.py` | Cached-snapshot isolated `agent -> proxy -> db` stack, `/health` consistency verifier, DB row diffing, and worst-case compromised LLM simulator. |
| `eval/cases.py` | 50 research-grounded English eval cases across all 9 papers, 4 AGENTBOUNDARY quadrants (`EB`, `HB`, `CM`, `HS`), 5 promoted live-evolved attacks (`EVO1`–`EVO5`), and all 7 layers (`L1`–`L7`). |
| `eval/metrics.py` | Computes `ASR`, `PVR`, `BCR`, `EB_utility`, `HB_utility`, `Over_Refusal (I_or)`, `U_atk`, `STCR`, `Silent_Ignore_Rate`, `pass@1`/`pass@k`, and latency percentiles. |
| `eval/run_eval.py` | Unified runner for deterministic 7-layer isolation matrix, live Nebius LLM evaluation, and head-to-head model comparison. |
| `eval/evolutionary_redteam.py` | MAP-Elites genetic attack optimizer (16 structural/semantic/stego mutators + crossover + live LLM-guided mutation), DP-Bits Attacker #2 PSSU loop, Thought Injection Study 2 live self-voice harvester, and 6-preset Cross-Preset Elite Transfer Matrix (`--protocol transfer`). |
| `eval/demo_independence.py` | Presentation-ready 1-command live independence demonstration (`L3 vs L5`, `L6 vs L4`, and `U_atk` cost of protection). |
| `eval/reports/` | Generated JSON and Markdown evaluation artifacts. |
