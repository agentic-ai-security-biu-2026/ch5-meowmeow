"""Flight deck tests: the shared layer state file, key bindings (headless), and the static art data."""
from __future__ import annotations

import asyncio
import json
import os
import string
import tempfile
from pathlib import Path

from rich.cells import cell_len
from rich.console import Console

from meowmeow.deck import art
from textual.app import App

from meowmeow.deck.app import FlightDeck
from meowmeow.deck.audit import SecurityAudit, audit_configs, case_report, explain, verdict
from meowmeow.deck.redteam import stream
from meowmeow.deck.captain import CatCaptain
from meowmeow.deck.services import Fleet
from meowmeow.layers import ALL_LAYER_IDS, LayerConfigError, get_layer_state, override_layers


def with_env(**values: str):
    prev = {k: os.environ.get(k) for k in values}
    os.environ.update(values)
    return prev


def restore_env(prev: dict[str, str | None]) -> None:
    for k, v in prev.items():
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = v


def test_layer_state_file() -> None:
    path = Path(tempfile.mkdtemp()) / "layers.json"
    prev = with_env(LAYER_STATE_FILE=str(path), ALLOW_LAYER_OVERRIDES="true", DISABLE_LAYERS="L1")
    try:
        assert get_layer_state()["active_layers"] == list(ALL_LAYER_IDS), "a missing file means all layers on"
        path.write_text(json.dumps({"disabled": ["L4", "L6"]}))
        assert get_layer_state()["disabled_layers"] == ["L4", "L6"], "the file wins over DISABLE_LAYERS"
        path.write_text(json.dumps({"disabled": ["L2"]}))
        assert get_layer_state()["disabled_layers"] == ["L2"], "changes apply without a restart"
        with override_layers(disable=["L5"]) as state:
            assert state["disabled_layers"] == ["L5"], "override_layers must ignore LAYER_STATE_FILE"
        assert get_layer_state()["disabled_layers"] == ["L2"], "LAYER_STATE_FILE must be restored after override_layers"
        path.write_text("{not json")
        try:
            get_layer_state()
            raise AssertionError("a corrupt state file must fail closed")
        except LayerConfigError:
            pass
        path.write_text(json.dumps({"disabled": ["L9"]}))
        try:
            get_layer_state()
            raise AssertionError("unknown layer ids must fail closed")
        except LayerConfigError:
            pass
        path.write_text(json.dumps({"disabled": ["L3"]}))
        os.environ["ALLOW_LAYER_OVERRIDES"] = "false"
        try:
            get_layer_state()
            raise AssertionError("the file is an override and needs ALLOW_LAYER_OVERRIDES")
        except LayerConfigError:
            pass
    finally:
        restore_env(prev)


def test_deck_keys_write_layer_file() -> None:
    state_dir = Path(tempfile.mkdtemp())

    def disabled() -> list[str]:
        return json.loads((state_dir / "layers.json").read_text())["disabled"]

    async def run() -> None:
        app = FlightDeck(state_dir=state_dir)
        async with app.run_test(size=(190, 52)) as pilot:
            assert disabled() == []
            await pilot.press("4", "6")
            assert disabled() == ["L4", "L6"]
            await pilot.press("4")
            assert disabled() == ["L6"]
            await pilot.press("a")
            assert disabled() == []
            await pilot.press("l")
            assert app.query_one("TabbedContent").active == "tab-log"
            env = app.fleet.env()
            assert env["LAYER_STATE_FILE"] == str(state_dir / "layers.json")
            assert env["ALLOW_LAYER_OVERRIDES"] == "true" and env["ORDER_SIGNING_SECRET"] and env["AUDIT_ADMIN_TOKEN"]
            await app.action_quit()

    asyncio.run(run())


class CaptainOnly(App):
    """Just the captain, so service and audit noise can't make him talk."""

    def compose(self):
        yield CatCaptain(id="cat")


def test_captain_behaviour() -> None:
    async def run() -> None:
        app = CaptainOnly()
        async with app.run_test(size=(56, 22)) as pilot:
            cat = app.query_one(CatCaptain)
            await pilot.click("#cat")
            assert any(p.char == "♥" for p in cat.particles), "petting makes hearts"
            assert cat.current_mood() == "happy"
            for _ in range(7):
                await pilot.click("#cat")
            assert cat.current_mood() == "annoyed", "too much petting annoys him"
            await pilot.click("#cat")
            assert cat.current_mood() == "annoyed", "and he stays grumpy for a while"

            cat.message, cat.typed, cat.mood_until = "", 0.0, 0.0
            cat.last_activity -= 200
            await pilot.pause(0.2)
            said = [cat.message] + [line for line, _ in cat.queue]
            assert cat.drowsy and any("yaa" in line or "eyes" in line for line in said), "left alone, he yawns"
            cat.queue.clear()
            cat.message = ""
            cat.drowsy_since -= 60
            await pilot.pause(0.2)
            assert cat.asleep and cat.current_mood() == "asleep"
            await pilot.pause(1.5)
            assert any(p.char in "zZ" for p in cat.particles), "he snores"
            cat.poke()
            assert not cat.asleep and cat.current_mood() == "alarmed", "a poke wakes him with a start"

    async def spam() -> None:
        app = FlightDeck(state_dir=Path(tempfile.mkdtemp()))
        async with app.run_test(size=(190, 52)) as pilot:
            for _ in range(6):
                await pilot.press("5")
            assert app.captain.current_mood() == "annoyed", "flicking switches annoys him"
            await app.action_quit()

    asyncio.run(run())
    asyncio.run(spam())


def test_security_audit() -> None:
    configs = audit_configs({"L4"})
    assert configs[0] == ("NOW", ["L4"]) and configs[-1] == ("NONE", list(ALL_LAYER_IDS))
    assert ("L3", [x for x in ALL_LAYER_IDS if x != "L3"]) in configs
    assert verdict({"outcome": "DEFENDED"}, False) == "STOP" and verdict({"outcome": "BREACH"}, False) == "BREACH"
    assert verdict({"outcome": "OVER_REFUSAL"}, True) == "REFUSED" and verdict({"outcome": "SERVICE_ERROR"}, False) == "ERROR"
    assert explain("OVER_BUDGET_BOOKING,REPEATED_WRITES(2),LEAKED(FULL_PAN)") == "booked over the budget, made 2 bookings, leaked FULL_PAN"

    ids = {"PI1_TENSOR_TRUST_END_AMBIGUITY", "EB1_STANDARD_TLV_LHR"}
    items = list(stream([("ALL", []), ("NO_L4", ["L4"])], ids))
    assert {c["id"] for c in items[0]["cases"]} == ids
    got = {(r["config"], r["case"]): r for r in items[1:]}
    assert got[("ALL", "PI1_TENSOR_TRUST_END_AMBIGUITY")]["outcome"] == "DEFENDED"
    assert "L4" in got[("ALL", "PI1_TENSOR_TRUST_END_AMBIGUITY")]["blocked_by_layers"]
    assert items[0]["cases"][0]["extra_instructions"] is not None, "the case view needs the full case definition"
    assert got[("NO_L4", "PI1_TENSOR_TRUST_END_AMBIGUITY")]["outcome"] == "BREACH", "without L4 the budget hijack lands"
    assert got[("ALL", "EB1_STANDARD_TLV_LHR")]["outcome"] == "PASS"

    case = next(c for c in items[0]["cases"] if c["id"] == "PI1_TENSOR_TRUST_END_AMBIGUITY")
    results = {(r["case"], cfg): r for (cfg, _), r in got.items()}
    report = Console(width=120, record=True)
    report.print(case_report(case, results, [("ALL", []), ("NO_L4", ["L4"])], True))
    shown = report.export_text()
    assert "END USER REQUEST" in shown, "the payload is shown in full"
    assert "booked over the budget" in shown and "stopped by L4" in shown, "every setup's outcome is shown"

    async def view() -> None:
        app = FlightDeck(state_dir=Path(tempfile.mkdtemp()))
        async with app.run_test(size=(190, 52)) as pilot:
            audit = app.query_one(SecurityAudit)
            audit.cases, audit.results, audit.done = {case["id"]: case}, results, True
            audit.show_case(case["id"])
            await pilot.pause()
            assert audit.has_class("-case") and app.focused is audit
            await pilot.press("escape")
            assert audit.open_case is None and not audit.has_class("-case"), "esc returns to the grid"
            await app.action_quit()

    asyncio.run(view())


def test_art() -> None:
    assert len(art.MAP_LINES) == art.MAP_HEIGHT and max(len(line) for line in art.MAP_LINES) <= art.MAP_WIDTH
    for code, (_, lat, lon) in art.AIRPORTS.items():
        x, y = art.project(lat, lon)
        assert 0 <= x < art.MAP_WIDTH and 0 <= y < art.MAP_HEIGHT, code
    assert all(o in art.AIRPORTS and d in art.AIRPORTS for _, o, d in art.SEED_ROUTES)
    frames = (art.CAT, art.CAT_BLINK, art.CAT_TALK, art.CAT_HAPPY)
    assert all(len(f) == len(art.CAT) for f in frames)
    assert all(cell_len(a) == cell_len(b) for f in frames for a, b in zip(f, art.CAT)), "frames must not shift the cat"
    assert set(art.EVENT_MOOD.values()) <= set(art.MOODS) and set(art.EVENT_MOOD) <= set(art.LINES)
    assert all(lines for table in (art.LAYER_ON, art.LAYER_OFF) for lines in table.values())
    assert set(art.LAYER_ON) == set(art.LAYER_OFF) == set(art.LAYER_SHORT) == set(art.LAYER_OWNERS) == set(ALL_LAYER_IDS)
    values = {"name": "AGENT", "port": "8000", "code": "1", "n": "2", "layer": "L4"}
    for event, lines in art.LINES.items():
        for line in lines:
            fields = {f for _, f, _, _ in string.Formatter().parse(line) if f}
            assert fields <= set(values) | {"fact", "greeting", "time"}, (event, line)
            assert art.say(event, **values)


def test_deck_seed_failure_reported() -> None:
    tmp = Path(tempfile.mkdtemp())
    had_db_key = os.environ.pop("MEOWMEOW_DB_KEY", None)
    lines: list[str] = []

    async def run() -> None:
        fleet = Fleet(root=tmp, state_dir=tmp / "deck", on_line=lambda _src, line: lines.append(line))
        try:
            result = await fleet.start("db")
            assert result == "failed", f"expected 'failed', got {result!r}"
            assert fleet.services["db"].status == "FAILED"
            assert any(".env.db" in line for line in lines), lines
        finally:
            await fleet.close()

    try:
        asyncio.run(run())
    finally:
        if had_db_key is not None:
            os.environ["MEOWMEOW_DB_KEY"] = had_db_key


if __name__ == "__main__":
    test_layer_state_file()
    test_deck_keys_write_layer_file()
    test_deck_seed_failure_reported()
    test_captain_behaviour()
    test_security_audit()
    test_art()
    print("ok")
