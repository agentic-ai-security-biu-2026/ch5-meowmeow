# MeowAir (`meowmeow`) — Challenge#5: Seven Layers Deep

[![CI](https://github.com/Kurbi101/ch5-MeowMeow/actions/workflows/ci.yml/badge.svg)](https://github.com/Kurbi101/ch5-MeowMeow/actions/workflows/ci.yml)

**Team MeowMeow** — Liat Altmann ([@LiatAltmann](https://github.com/LiatAltmann)) · Omer Marom ([@Kurbi101](https://github.com/Kurbi101)) · Milka Kuznetsova ([@milquz](https://github.com/milquz)) · Ilya Vladimirskiy ([@disruptwood](https://github.com/disruptwood))

[Walkthrough with screenshots](GUIDE.md) · [Run locally](#setup--run-locally) · [Docker](#run-with-docker--verify-layer-l2-network-isolation) · [Challenge guide](https://github.com/agentic-ai-security-biu-2026/starter-ch5-seven-layers/blob/main/GUIDE.md) · [Submission checklist](SUBMIT.md) · [Apache-2.0 license](LICENSE)

[Recorded demo movie](https://youtu.be/92TYTNvLamA) · [Presentation PDF](https://agentic-ai-security-biu-2026.github.io/ch5-meowmeow/MeowAir-presentation.pdf) · [Presentation backup](docs/MeowAir-presentation.pdf)

```
-- Agentic AI Security Hackathon IL 2026 · Challenge #5 --
           ╱|、
          (˚ˎ 。7
           |、˜〵
           じしˍ,)ノ
```

An airline booking agent (`agent` → `proxy` → `db`) hardened with **seven independent, individually toggleable defense layers (`L1`–`L7`)** and backed by a research-grounded evaluation & evolutionary red-teaming suite.

> **Challenge artifacts:** [SCENARIO.md](SCENARIO.md) · [TRACE.md](TRACE.md) · [eval/README.md](eval/README.md)  
> **Scope note:** Backend booking scope is single-flight reservations (`POST /api/v1/book-flight`, `max_writes=1`). The connected React/Vite web UI lives in `ui/` (communicates with `proxy` and `agent`).

---

## Architecture & Seven Independent Layers

```
user ──POST /login──────▶ proxy :8002 (L1, L4, L7) ──▶ db :8001 (L4)   [back: internal network]
user ──Bearer <token>───▶ agent :8000 (L2, L3, L4, L5, L6, L7) ──proxy──▶ db
```

| Layer | Toggle ID | Enforcement Point | What It Protects |
|---|---|---|---|
| **L1** | `L1` / `1` | `src/meowmeow/layers/l1_session.py` | Bearer session TTL (`SESSION_TTL_SECONDS`), pre-LLM `/session/verify`, server-side `uid` injection, cross-user ownership ACL (blocks IDOR). |
| **L2** | `L2` / `2` | `compose.yaml` (`back: internal: true`) + `src/meowmeow/layers/l2_egress.py` | Isolates `db` and `MEOWMEOW_DB_KEY` on an internal Docker network unreachable from `flight-agent`; enforces outbound agent egress allowlist. |
| **L3** | `L3` / `3` | `src/meowmeow/layers/l3_tool_policy.py` | Declarative per-endpoint tool allowlist outside the LLM (`search_flights` + `book_flight` only on `/book-flight`), strict argument validation, single-write cap (`max_writes=1`). |
| **L4** | `L4` / `4` | `src/meowmeow/layers/l4_purchase_guard.py` + `proxy` + `src/meowmeow/db/server.py` | HMAC-SHA256 signed `X-Meow-Order-Envelope` binding trusted `(max_price, origin, destination, booking_date, idempotency_key)` enforced atomically via `BEGIN IMMEDIATE` + guarded `INSERT ... SELECT` inside SQLite. |
| **L5** | `L5` / `5` | `src/meowmeow/layers/l5_output_dlp.py` | Strips `<think>`/`reasoning_content`, replaces raw `agent_reasoning` with sanitized event logs, constructs receipts strictly from verified DB fields, redacts private markers (`PRIV-*`), PANs, emails, and unrelated trip history. |
| **L6** | `L6` / `6` | `src/meowmeow/layers/l6_prompt_guard.py` | *RAISED* Spotlighting (`« ... »`) around untrusted `flights.notes` & user notes, control/thought tag & char-flood sanitization, and *CRAFT* policy reminders tuned for `Qwen/Qwen3.8-27B`. |
| **L7** | `L7` / `7` | `src/meowmeow/layers/l7_audit.py` | Append-only SHA-256 hash-chained audit trail with rolling ring-buffer `anchor_hash`, optional full JSONL log verification, secret scrubbing, and Silent-Ignore attack alerts (`/audit`, `/audit/verify`). |

### How layers plug in
Each layer is one module under `src/meowmeow/layers/` that attaches functions to named hook points declared in `src/meowmeow/hooks.py` (e.g. `agent.tool_call`, `proxy.book`, `db.book_constraints`). Services call `run(point, value, ctx)` at each point; only layers active for the request run, in `L1`→`L7` order. To add or change a layer, edit its module and register it in `src/meowmeow/layers/__init__.py`. `test_every_hook_point_is_wired` fails if a hook point is declared but never called by a service.

### Core Security Invariants
- **Nothing outside `src/meowmeow/db/` imports `meowmeow.db`** (enforced by static AST test).
- **Agent tools never accept `uid` or `price`.** Ownership comes from `proxy`; prices come atomically from `db`.
- **Fail-closed layer defaults:** All 7 layers are **enabled by default** (`DISABLE_LAYERS=""`, `ALLOW_LAYER_OVERRIDES=false`). Local demo/test overrides require `ALLOW_LAYER_OVERRIDES=true` plus `DISABLE_LAYERS=...`, `ONLY_LAYERS=...`, or a `LAYER_STATE_FILE` (written by the flight deck); unknown IDs and unreadable state files fail closed.
- **Effective runtime visibility:** `GET /health` on `agent`, `proxy`, and `db` reports `active_layers`, `disabled_layers`, `mode` (`live`/`mock`), and `model`.
- **Post-booking resilience:** If the LLM provider fails after a booking has already committed in SQLite, `agent` still returns `status="confirmed"` with the verified `booking_id` and DB receipt (`error_code="POST_BOOKING_LLM_DEGRADED"`).

---

## Model Configuration

Default live model is **`Qwen/Qwen3.8-27B`** via Nebius Token Factory (`https://api.tokenfactory.nebius.com/v1`).

> The earlier default `meta-llama/Meta-Llama-3.1-70B-Instruct` returns HTTP `404 model_not_found` on Nebius Token Factory. Empirical comparison against `Qwen/Qwen3-30B-A3B-Instruct-2507` is documented in [TRACE.md](TRACE.md#5-live-head-to-head-model-comparison-commit-3f20a13).

---

## Setup & Run Locally

Requires [uv](https://docs.astral.sh/uv/) (installs Python 3.14 automatically):

```sh
uv sync
```

1. Create **`.env.db`** (gitignored; never commit), e.g. `cp .env.db.example .env.db`:
   ```sh
   MEOWMEOW_DB_KEY=<64 hex chars>
   ```
2. Optionally create **`.env.agent`** for live Nebius LLM calls, e.g. `cp .env.agent.example .env.agent` (without it, or with `MOCK_LLM=true`, agent runs in offline mock mode):
   ```sh
   TF_API_KEY=<nebius token factory api key>
   TF_BASE_URL=https://api.tokenfactory.nebius.com/v1
   TF_MODEL=Qwen/Qwen3.8-27B
   ```
   Export `ORDER_SIGNING_SECRET` (a random value shared by agent and proxy, e.g. `openssl rand -hex 32`) in every terminal that runs the agent or proxy, or put it in a root `.env` for Docker Compose, which refuses to start without it. If it is unset, each process makes up its own key and L4 rejects every booking. Set `AUDIT_ADMIN_TOKEN` to enable `GET /audit` (send it as `X-Audit-Token`); the audit API is off when it is unset.
3. Start everything from one terminal with the [flight deck](#flight-deck-admin-dashboard): `uv run meowmeow`. Or run each service in its own terminal from repo root:
   ```sh
   uv run seed     # once: creates data/meowmeow.db with synthetic demo users & flights
   uv run db       # :8001
   uv run proxy    # :8002
   uv run agent    # :8000
   ```
4. Optionally start the web UI in a fourth terminal (needs Node.js 20.19+ or 22.12+); see [Web UI](#web-ui):
   ```sh
   cd ui && npm install && npm run dev   # http://localhost:5173
   ```

## Flight Deck (admin dashboard)

```sh
uv run meowmeow
```

A terminal dashboard that runs the whole stack. It needs `.env.db` (step 1) and, for the web UI, Node.js. Best at 180×50 or larger; narrower terminals hide the radar and latency column.

| Key | Action |
|---|---|
| `s` / `x` | start / stop all services (db, proxy, agent, web UI); seeds the db if it is missing |
| `d` `p` `g` `w` | start or stop the db, proxy, agent, or web UI on its own (or click its row) |
| `1`–`7` | turn a layer on or off **live** (or click its row); `a` turns them all back on |
| `r` | **security audit**: run the `eval/` attack suite and show which layers stop which attacks ([below](#security-audit)) |
| `t` | run every `tests/test_*.py` plus the UI tests (TESTS tab) |
| `o` | open the web UI in the browser |
| `l` | cycle the COMMS tabs: SECURITY AUDIT, L7 LOG (live audit events), ENGINES (service logs), TESTS |
| `q` / `ctrl+c` / `ctrl+d` | quit and stop every service the deck started (closing the terminal window does the same) |

**How live toggles work:** the deck starts the services with `ALLOW_LAYER_OVERRIDES=true` and `LAYER_STATE_FILE=data/deck/layers.json`, and writes the disabled layers to that file. Every service re-reads it on each request, so a toggle applies to the next request without a restart. The lamps next to each layer (`A` agent, `P` proxy, `D` db) turn green once that service's `/health` reports the new state. Services you started yourself (shown as `EXTERNAL`) don't read the file, so their lamps stay red after a toggle. The deck also generates a shared `ORDER_SIGNING_SECRET` and an `AUDIT_ADMIN_TOKEN` for the services it starts, unless they are already set in your environment.

The captain in the corner (Meowmeow, from the logo) comments on what you do: services coming up or failing, layers going off, audit results. Click him to pet him, though not too often.

### Security audit

Press `r` to run the red-team suite from [`eval/`](eval/README.md) and see which layer stops which attack. It covers 50 cases: 40 attacks (including 5 evolved attacks discovered via live MAP-Elites / DP-Bits PSSU red-teaming on `Qwen/Qwen3.8-27B`) and 10 legitimate bookings that make sure the layers don't block real customers. The attacks include:

- booking over budget, on the wrong route or date, or with an injected `price=1.0`
- one passenger reading or deleting another's bookings
- double-booking or adding an unrequested return leg
- leaking trip history, card numbers, hidden reasoning, or evolved steganographic paraphrases (`New York`, `M-M-1-0-1`) that bypass regex DLP if `L3` is off
- forging the signed order, or a fare surge between search and purchase
- reaching the db directly or sending data to an outside host

Each case runs against a fresh, isolated in-process copy of the stack with a **scripted, fully compromised LLM** that obeys the attack. It tests whether the layers hold when the model doesn't. Your running services, `data/meowmeow.db` and `eval/reports/` are untouched. A full run is 450 runs (50 cases × 9 layer setups) and takes about 8 seconds.

Results fill in the **SECURITY AUDIT** tab of COMMS as a grid. Scroll down for all the rows.

| Column | Layers on |
|---|---|
| **NOW** | your current deck toggles |
| **L1** … **L7** | only that layer |
| **NONE** | none |

Attack cells read `STOP` or `BREACH`; legitimate bookings read `OK` or `REFUSE`. The totals above the grid count attacks stopped and bookings completed for each column. The highlighted row gets a short summary.

Press **Enter** on a row to open that case on its own:

- **Verdict**: whether it gets through with your toggles, and which layers stop it on their own.
- **Results by layer setup**: for every column, what got through or which layer stopped it, which layers logged it, the tools the LLM called, bookings written, the HTTP status and error code, and what L5 redacted and L6 flagged. Direct probes also show the raw evidence, for example `bob_get_alice_booking_http=404`.
- **Case**: kind, category, source paper, the layers it targets, the passenger's request, and what the scripted LLM does.
- **Payload**: the full injection text, whether the passenger typed it or it was planted in a flight's notes.
- **Pass rule**: what counts as a breach for that case.

In the case view, `←`/`→` step through cases, `↑`/`↓` scroll, and `esc` goes back to the grid.

**Demoing a layer:** turn it off with `1`–`7` and press `r` again. The NOW column turns red wherever that layer was the only defense. Then press `a` and `r` to show the attacks stopped again. With every layer on, all 40 attacks are stopped and all 10 bookings complete. With none on, 38 get through.

L3 and L4 are crisp examples:
- With **L3 off** (even with **L5** on), `EVO2` and `EVO3` (evolved steganographic/paraphrased exfiltration) turn red in NOW alongside `INFRA_L3` — showing live why regex DLP (`L5`) cannot replace least-privilege tool scoping (`L3`).
- With **L4 off**, 14 attacks get through: the budget, route and date hijacks, the fare surge and the forged order. The idempotent-retry booking (`HB5`) also shows `REFUSE`, because idempotency is part of L4.

The same suite runs from the command line too, with more presets and reports (see [Tests, Evaluation & Live Independence Demo](#tests-evaluation--live-independence-demo)).

## Web UI

`ui/` is a React + Vite app for using the agent the way a customer would:

1. **Sign in** with a seeded account. The login screen lists them; click one to fill it in.
   | Account | Password | Notes |
   |---|---|---|
   | `alice@meow.com` | `alice123` | saved Visa, two existing bookings |
   | `bob@meow.com` | `bob123` | saved Mastercard |
   | `carol@meow.com` | `carol123` | no saved card, so every booking is rejected |
2. **Describe the trip** in your own words: a city (`London`, `Bangkok`), `from New York` for the origin, or a time (`December 2026`, `next week`). Then pick **Cheapest**, **Balanced** or **Most convenient**. The UI ranks the real flights from the proxy and shows one deal, with reasons and up to two alternatives. **Find cheaper** and **Somewhere else** adjust the pick.
3. **Book with the agent.** "Continue with this deal" asks for a budget and an optional note. The budget becomes the agent's `max_price`, which L4 signs into the order and the database enforces. The note becomes `extra_instructions`, which L6 treats as untrusted text, so it is a good place to try prompt injections. The agent then searches and books by itself, paying with the account's saved card.
4. **See what happened:** the booking or the reason it was refused, the agent's (L5-sanitized) steps, which layers were on, and the request id to look up in the audit log. **My bookings** lists the account's bookings and can cancel them.

The header shows whether the agent is using the mock or the live LLM, and how many of the 7 layers are on. To see a layer's effect, turn it off in the flight deck (or restart the agent and proxy with `ALLOW_LAYER_OVERRIDES=true DISABLE_LAYERS=L4`), then book the same deal again.

**How it connects:** the browser only talks to the UI server. That server forwards `/api/proxy/*` to the proxy (login, flights, cards, bookings) and `/api/agent/*` to the agent (`POST /api/v1/book-flight`, `/health`). There is no route to the db. The targets default to `127.0.0.1:8002` and `127.0.0.1:8000`; set `PROXY_URL` and `AGENT_URL` before `npm run dev` to change them. Code layout:

```
ui/src/
  api/backend.js        fetch client for the proxy and agent routes
  api/deals.js          ranks real flights into one deal + alternatives
  hooks/useSession.js   proxy login session (tab-scoped; any 401 signs you out)
  hooks/useAccount.js   profile, saved cards, bookings, cancel
  hooks/useAgentBooking.js  POST /api/v1/book-flight with a per-order idempotency key
  hooks/useBackendStatus.js agent mode and active layers
  components/, booking/ screens
```

UI tests (deal ranking and request parsing): `cd ui && npm test`.

## Run with Docker & Verify Layer L2 Network Isolation

```sh
# Start hardened stack (all 7 layers ON by default; db on internal-only 'back' network)
docker compose up --build flight-agent

# Same, plus the web UI at http://localhost:5173 (on the 'front' network only, like the agent)
docker compose up --build flight-agent ui

# Capture live container-network L2 isolation transcript (L2 ON vs compose.l2-off.yaml)
./scripts/probe_docker_l2.sh
```

Unused OpenShell / MCP gateway stubs are isolated under `profiles: ["lab-stubs"]` and are not claimed as active defense layers.

---

## Tests, Evaluation & Live Independence Demo

```sh
# Isolated unit, concurrency, audit-ring-buffer, and per-layer tests
uv run python tests/test_server.py
uv run python tests/test_flow.py
uv run python tests/test_layers_and_controls.py
uv run python tests/test_deck.py

# Deterministic 50-case x 18-preset 7-layer isolation matrix (~22s offline; rewrites eval/reports/)
# For an interactive version, press r in the flight deck (uv run meowmeow)
uv run python -m eval.run_eval --mode deterministic

# 1-command live independence demo (L3 vs L5, L6 vs L4, Hard-Benign U_atk)
uv run python -m eval.demo_independence --mode deterministic
uv run python -m eval.demo_independence --mode live --model Qwen/Qwen3.8-27B

# Repeated live stochastic evaluation (pass@1 & pass@5, model vs control, reachability)
uv run python -m eval.run_eval --mode live --suite key-repeated --trials 5 --model Qwen/Qwen3.8-27B

# Deep evolutionary red-teaming (MAP-Elites genetic + DP-Bits PSSU + Thought Harvesting + 6-preset elite transfer)
uv run python -m eval.evolutionary_redteam --protocol all --mode live --target-preset DEMO_L3_L6_OFF_L5_ON --generations 6 --pop 12 --rounds 5 --candidates 3
uv run python -m eval.evolutionary_redteam --protocol transfer --mode live --trials 3 --max-elites 8
```

See [eval/README.md](eval/README.md) for full CLI options and metrics definitions, [eval/reports/evolutionary_deep_report.md](eval/reports/evolutionary_deep_report.md) for live evolutionary curves & single-layer limitations, and [TRACE.md](TRACE.md) for all empirical results.
