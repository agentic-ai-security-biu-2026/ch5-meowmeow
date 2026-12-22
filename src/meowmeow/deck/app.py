"""The MeowAir flight deck: start/stop services, toggle layers live, watch health, audit, and tests."""
from __future__ import annotations

import random
import time
import webbrowser
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from rich.text import Text
from textual import events
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.theme import Theme
from textual.widgets import Footer, RichLog, Sparkline, Static, TabbedContent, TabPane

from meowmeow.deck import art
from meowmeow.deck.audit import SecurityAudit
from meowmeow.deck.captain import CatCaptain
from meowmeow.deck.services import Fleet
from meowmeow.deck.widgets import (
    ACCENT, AMBER, GREEN, INK, LINE, MUTED, NAVY, RED, SEA,
    DepartureBoard, Marquee, Radar, RouteMap,
)
from meowmeow.layers import ALL_LAYER_IDS

STATUS_COLOR = {"ONLINE": GREEN, "STARTING": AMBER, "EXTERNAL": SEA, "FAILED": RED, "OFFLINE": LINE}
SERVICE_KEYS = {"db": "d", "proxy": "p", "agent": "g", "ui": "w"}
TLV = ZoneInfo("Asia/Jerusalem")
THEME = Theme(
    name="meowair", primary=ACCENT, secondary=SEA, accent=ACCENT, foreground=INK, background=NAVY,
    surface="#0d1c24", panel="#11252e", success=GREEN, warning=AMBER, error=RED, dark=True,
)


class ServiceRow(Static):
    """One engine: status lamp, port, pid and latency. Click to start or stop it."""

    def __init__(self, key: str) -> None:
        super().__init__(classes="service-row")
        self.key = key

    def show(self, fleet: Fleet) -> None:
        svc = fleet.services[self.key]
        color = STATUS_COLOR[svc.status]
        lamp = "●" if svc.status != "OFFLINE" else "○"
        text = Text()
        text.append(f" {lamp} ", style=f"bold {color}")
        text.append(f"{svc.label:<8}", style=f"bold {INK}")
        text.append(f":{svc.port:<6}", style=MUTED)
        text.append(f"{svc.status:>9}", style=f"bold {color}")
        text.append(f"  [{SERVICE_KEYS[self.key]}]\n", style=LINE)
        detail = []
        if svc.running:
            detail.append(f"pid {svc.proc.pid}")
        if svc.status in ("ONLINE", "EXTERNAL"):
            detail.append(f"{svc.latency[-1]:.0f} ms")
        if svc.status == "EXTERNAL":
            detail.append("not launched here")
        if svc.status == "FAILED":
            detail.append(f"exit {svc.exit_code} · see ENGINES")
        if self.key == "agent" and svc.health:
            detail.append(f"{svc.health.get('mode', '?')} llm")
        text.append("   " + " · ".join(detail), style=MUTED)
        self.update(text)

    def on_click(self) -> None:
        self.app.action_service(self.key)


class LayerRow(Static):
    """A defense layer switch with per-service acknowledgement lamps. Click to toggle."""

    def __init__(self, layer_id: str) -> None:
        super().__init__(classes="layer-row")
        self.layer_id = layer_id

    def show(self, fleet: Fleet) -> None:
        on = self.layer_id not in fleet.disabled
        text = Text()
        text.append(f" {self.layer_id} ", style=f"bold {INK}")
        if on:
            text.append(" ▮▮▮ ARMED ", style=f"bold {NAVY} on {GREEN}")
        else:
            text.append(" ▯▯▯  OFF  ", style=f"bold {INK} on #6b1f2a")
        text.append(f" {art.LAYER_SHORT[self.layer_id]:<17}", style=INK if on else MUTED)
        for owner in art.LAYER_OWNERS[self.layer_id]:
            reported = fleet.layer_reported(owner, self.layer_id)
            color = LINE if reported is None else (GREEN if reported == on else RED)
            text.append(f"{owner[0].upper()}●", style=f"bold {color}")
        self.update(text)

    def on_click(self) -> None:
        self.app.action_toggle_layer(int(self.layer_id[1]))


class FlightDeck(App):
    """Admin dashboard for the local MeowAir stack."""

    CSS_PATH = "deck.tcss"
    HORIZONTAL_BREAKPOINTS = [(0, "-narrow"), (178, "-wide")]
    TITLE = "MeowAir Flight Deck"
    BINDINGS = [
        Binding("1", "toggle_layer(1)", "Layers", key_display="1-7"),
        *(Binding(str(n), f"toggle_layer({n})", show=False) for n in range(2, 8)),
        Binding("a", "arm_all", "Arm all"),
        Binding("s", "start_all", "Start all"),
        Binding("x", "stop_all", "Stop all"),
        Binding("d", "service('db')", "DB", show=False),
        Binding("p", "service('proxy')", "Proxy", show=False),
        Binding("g", "service('agent')", "Agent", show=False),
        Binding("w", "service('ui')", "Web UI", show=False),
        Binding("r", "audit", "Security audit"),
        Binding("t", "tests", "Unit tests"),
        Binding("o", "open_ui", "Open UI"),
        Binding("l", "next_tab", "Comms"),
        Binding("q", "quit", "Quit"),
        Binding("ctrl+c", "quit", show=False, priority=True),
        Binding("ctrl+d", "quit", show=False, priority=True),
    ]

    def __init__(self, state_dir: Path | None = None) -> None:
        super().__init__()
        self.fleet = Fleet(state_dir=state_dir, on_line=self.log_line)
        self.tests_running = False
        self.started = time.monotonic()
        self.last_deny = 0.0
        self.denies = 0
        self.toggles: deque[float] = deque(maxlen=6)
        self.last_spam = 0.0

    def compose(self) -> ComposeResult:
        with Horizontal(id="top"):
            yield Static(Text(art.LOGO, style=f"bold {ACCENT}"), id="logo")
            yield Static(id="title")
            yield Static(id="gauges")
        yield Marquee(id="marquee")
        with Horizontal(id="instruments"):
            with Vertical(id="left"):
                with Vertical(id="systems", classes="panel"):
                    for key in self.fleet.services:
                        yield ServiceRow(key)
                    yield Static(id="sysinfo")
                with Vertical(id="layers", classes="panel"):
                    for lid in ALL_LAYER_IDS:
                        yield LayerRow(lid)
            with Vertical(id="middle"):
                yield RouteMap(id="map", classes="panel")
                yield DepartureBoard(id="board", classes="panel")
            with Vertical(id="right"):
                yield Radar(id="radar", classes="panel")
                with Vertical(id="altitude", classes="panel"):
                    for key in ("agent", "proxy", "db"):
                        with Horizontal(classes="alt-row"):
                            yield Static(self.fleet.services[key].label, classes="alt-label")
                            yield Sparkline([0.0], id=f"spark-{key}")
                            yield Static("--", id=f"alt-{key}", classes="alt-value")
        with Horizontal(id="bottom"):
            with TabbedContent(id="comms", classes="panel"):
                with TabPane("SECURITY AUDIT", id="tab-audit"):
                    yield SecurityAudit(self.fleet.disabled, self.fleet.root, id="audit")
                with TabPane("L7 LOG", id="tab-log"):
                    yield RichLog(id="log-audit", max_lines=500, wrap=True)
                with TabPane("ENGINES", id="tab-engines"):
                    yield RichLog(id="log-engines", max_lines=800, wrap=True)
                with TabPane("TESTS", id="tab-tests"):
                    yield RichLog(id="log-tests", max_lines=2000, wrap=True)
            yield CatCaptain(id="cat", classes="panel")
        yield Footer()

    def on_mount(self) -> None:
        self.register_theme(THEME)
        self.theme = THEME.name
        titles = {
            "systems": "◈ ENGINES", "map": "◈ ROUTE MAP", "radar": "◈ RADAR · TLV", "layers": "◈ DEFENSE LAYERS",
            "board": "◈ DEPARTURES", "altitude": "◈ ALTITUDE · RESPONSE ms", "comms": "◈ COMMS", "cat": "◈ CAPTAIN",
        }
        for wid, title in titles.items():
            self.query_one(f"#{wid}").border_title = title
        self.query_one("#layers").border_subtitle = "A agent · P proxy · D db"
        self.query_one("#log-audit", RichLog).write(Text("L7 audit events from the agent and proxy appear here.", style=MUTED))
        self.say("hello")
        self.refresh_panels()
        self.set_interval(1.0, self.poll_health)
        self.set_interval(1.5, self.poll_audit)
        self.set_interval(6.0, self.poll_flights)
        self.set_interval(1.0, self.refresh_header)
        self.refresh_header()

    @property
    def captain(self) -> CatCaptain:
        return self.query_one(CatCaptain)

    def say(self, event: str, **values: Any) -> None:
        self.captain.say(art.say(event, **{k: str(v) for k, v in values.items()}), art.EVENT_MOOD.get(event, "content"))

    def on_key(self, event: events.Key) -> None:
        self.captain.poke()

    def on_mouse_down(self, event: events.MouseDown) -> None:
        self.captain.poke()

    def log_line(self, source: str, line: str) -> None:
        if source == "tests":
            self.query_one("#log-tests", RichLog).write(Text.from_ansi(line))
            return
        text = Text(f"{self.fleet.services[source].label:<7}│ ", style=f"bold {SEA}")
        text.append_text(Text.from_ansi(line))
        self.query_one("#log-engines", RichLog).write(text)

    def refresh_panels(self) -> None:
        for row in self.query(ServiceRow):
            row.show(self.fleet)
        for row in self.query(LayerRow):
            row.show(self.fleet)
        info = Text()
        info.append(" signing secret ", style=MUTED)
        info.append("shared ✓\n", style=GREEN)
        info.append(" audit token    ", style=MUTED)
        info.append("set ✓\n", style=GREEN)
        info.append(" layer file     ", style=MUTED)
        layer_file = self.fleet.layer_file
        info.append(str(layer_file.relative_to(self.fleet.root)) if layer_file.is_relative_to(self.fleet.root) else f"…/{layer_file.parent.name}/{layer_file.name}", style=INK)
        self.query_one("#sysinfo", Static).update(info)
        for key in ("agent", "proxy", "db"):
            svc = self.fleet.services[key]
            self.query_one(f"#spark-{key}", Sparkline).data = list(svc.latency)
            value = f"{svc.latency[-1]:5.0f} ms" if svc.status in ("ONLINE", "EXTERNAL") else "   -- "
            self.query_one(f"#alt-{key}", Static).update(Text(value, style=f"bold {STATUS_COLOR[svc.status]}"))

    def refresh_header(self) -> None:
        now = datetime.now(timezone.utc)
        up = int(time.monotonic() - self.started)
        title = Text()
        title.append("FLIGHT DECK", style=f"bold {INK}")
        title.append("  ·  ADMIN CONSOLE\n", style=MUTED)
        title.append(f"UTC {now:%H:%M:%S}   TLV {now.astimezone(TLV):%H:%M:%S}   ", style=f"bold {SEA}")
        title.append(f"T+{up // 3600:02d}:{up // 60 % 60:02d}:{up % 60:02d}", style=AMBER)
        self.query_one("#title", Static).update(title)
        armed = len(ALL_LAYER_IDS) - len(self.fleet.disabled)
        online = sum(s.status in ("ONLINE", "EXTERNAL") for s in self.fleet.services.values())
        gauges = Text(justify="right")
        gauges.append("DEFENSE ", style=MUTED)
        gauges.append("▰" * armed, style=f"bold {GREEN if armed == 7 else AMBER}")
        gauges.append("▱" * (7 - armed), style=RED)
        gauges.append(f" {armed}/7\n", style=f"bold {INK}")
        gauges.append("ENGINES ", style=MUTED)
        for svc in self.fleet.services.values():
            gauges.append("●" if svc.status != "OFFLINE" else "○", style=f"bold {STATUS_COLOR[svc.status]}")
        gauges.append(f"    {online}/4\n", style=f"bold {INK}")
        agent = self.fleet.services["agent"].health
        gauges.append("LLM ", style=MUTED)
        gauges.append(f"{agent.get('mode', '?')} · {agent.get('model', '?')}" if agent else "agent offline", style=SEA)
        self.query_one("#gauges", Static).update(gauges)

    async def poll_health(self) -> None:
        for svc, _old, new in await self.fleet.poll():
            if new == "ONLINE":
                self.say("online", name=svc.label, port=svc.port)
            elif new == "FAILED":
                self.say("failed", name=svc.label, code=svc.exit_code)
            elif new == "OFFLINE":
                self.say("offline", name=svc.label)
            elif new == "EXTERNAL":
                self.say("external", name=svc.label)
        self.refresh_panels()

    async def poll_audit(self) -> None:
        log = self.query_one("#log-audit", RichLog)
        colors = {"ALLOW": GREEN, "DENY": RED, "ALERT": RED, "ERROR": RED, "SANITIZE": AMBER, "REDACT": AMBER, "SPOTLIGHT": AMBER}
        for source, ev in await self.fleet.audit_events():
            decision = ev.get("decision", "?")
            text = Text()
            text.append(f"{ev.get('timestamp', '')[11:19]} ", style=MUTED)
            text.append(f"{source[:5]:<6}", style=SEA)
            text.append(f"{ev.get('layer', ''):<4}", style=f"bold {INK}")
            text.append(f"{decision:<10}", style=f"bold {colors.get(decision, MUTED)}")
            text.append(f"{ev.get('event_type', '')} ", style=INK)
            text.append(f"{ev.get('reason_code', '')} ", style=MUTED)
            text.append(f"req {str(ev.get('request_id', ''))[:8]}", style=LINE)
            log.write(text)
            details = ev.get("details") or {}
            if ev.get("event_type") == "request_end" and details.get("status") == "confirmed":
                self.say("booked")
            elif decision == "ALERT":
                self.say("alert")
            elif decision == "DENY" and ev.get("event_type") != "request_end":
                self.denies += 1
                self.captain.look(-1)
                if self.denies % 5 == 0:
                    self.say("deny_count", n=self.denies)
                elif time.monotonic() - self.last_deny > 4:
                    self.last_deny = time.monotonic()
                    self.say("deny", layer=ev.get("layer", "a layer"))

    async def poll_flights(self) -> None:
        flights = await self.fleet.flights()
        self.query_one(DepartureBoard).set_flights(flights)
        self.query_one(RouteMap).set_routes(flights)

    def action_toggle_layer(self, number: int) -> None:
        lid = f"L{number}"
        enable = lid in self.fleet.disabled
        self.fleet.set_layer(lid, enable)
        now = time.monotonic()
        self.toggles.append(now)
        self.captain.look(-1)
        if len(self.toggles) == self.toggles.maxlen and now - self.toggles[0] < 6 and now - self.last_spam > 10:
            self.last_spam = now
            self.captain.interrupt(art.say("spam"), "annoyed")
        else:
            self.captain.say(random.choice((art.LAYER_ON if enable else art.LAYER_OFF)[lid]), "smug" if enable else "worried")
        self.refresh_panels()
        self.refresh_header()

    def action_arm_all(self) -> None:
        self.fleet.disabled.clear()
        self.fleet.write_layers()
        self.say("all_on")
        self.refresh_panels()
        self.refresh_header()

    def action_service(self, key: str) -> None:
        self.run_worker(self._toggle_service(key), group="services")

    async def _toggle_service(self, key: str) -> None:
        svc = self.fleet.services[key]
        if svc.running:
            await self.fleet.stop(key)
        else:
            await self._start(key)
        await self.poll_health()

    async def _start(self, key: str) -> None:
        svc = self.fleet.services[key]
        result = await self.fleet.start(key)
        if result == "starting":
            self.say("starting", name=svc.label)
        elif result == "failed":
            self.say("failed", name=svc.label, code=svc.exit_code)
        else:
            self.say("external" if result == "external" else "already", name=svc.label)

    def action_start_all(self) -> None:
        async def start_all() -> None:
            for key in self.fleet.services:
                if not self.fleet.services[key].running and self.fleet.services[key].status != "EXTERNAL":
                    await self._start(key)
            await self.poll_health()

        self.run_worker(start_all(), group="services")

    def action_stop_all(self) -> None:
        async def stop_all() -> None:
            await self.fleet.stop_all()
            await self.poll_health()

        self.run_worker(stop_all(), group="services")

    def action_tests(self) -> None:
        if self.tests_running:
            self.say("tests_busy")
            return
        self.tests_running = True
        self.query_one(TabbedContent).active = "tab-tests"
        self.say("tests_start")
        self.run_worker(self._run_tests(), group="tests")

    async def _run_tests(self) -> None:
        log = self.query_one("#log-tests", RichLog)
        log.write(Text(f"── preflight {datetime.now():%H:%M:%S} ──", style=f"bold {ACCENT}"))
        try:
            results = await self.fleet.run_checks(self.log_line)
        finally:
            self.tests_running = False
        for name, ok in results:
            log.write(Text(f"{'PASS' if ok else 'FAIL'}  {name}", style=f"bold {GREEN if ok else RED}"))
        failed = sum(not ok for _, ok in results)
        self.say("tests_fail" if failed else "tests_pass", n=failed)

    def action_audit(self) -> None:
        self.query_one(TabbedContent).active = "tab-audit"
        if self.query_one(SecurityAudit).run():
            self.say("audit_start")

    def audit_finished(self, breaches: int, refused: int) -> None:
        if breaches:
            self.say("audit_breach", n=breaches)
        elif refused:
            self.say("audit_refused", n=refused)
        else:
            self.say("audit_clean")

    def action_open_ui(self) -> None:
        if self.fleet.services["ui"].status not in ("ONLINE", "EXTERNAL"):
            self.say("no_ui")
            return
        self.say("open_ui")
        webbrowser.open(self.fleet.services["ui"].url)

    def action_next_tab(self) -> None:
        tabs = self.query_one(TabbedContent)
        order = ["tab-audit", "tab-log", "tab-engines", "tab-tests"]
        tabs.active = order[(order.index(tabs.active) + 1) % len(order)]

    async def action_quit(self) -> None:
        await self.fleet.close()
        self.exit()
