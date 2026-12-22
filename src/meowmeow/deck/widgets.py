"""Animated flight-deck instruments: radar, route map, departures board, marquee, and the captain."""
from __future__ import annotations

import math
import random
import string
from datetime import datetime
from typing import Any

from rich.text import Text
from textual.widget import Widget

from meowmeow.deck import art

NAVY = "#0a161d"
INK = "#e9f2f5"
MUTED = "#98adb6"
LINE = "#23414e"
ACCENT = "#ff5aae"
ACCENT_DIM = "#6b2a4d"
SEA = "#5cc8e0"
LAND = "#2f6577"
GREEN = "#5fd39b"
RED = "#ff8a80"
AMBER = "#e7a06a"
RADAR_TRAIL = ("#0d2a33", "#0f3540", "#11414d", "#134e5b", "#16606e", "#1a7a87", "#22a0ad", "#3fd0dc")


def _bearing_km(a: str, b: str) -> tuple[float, float]:
    _, lat1, lon1 = art.AIRPORTS[a]
    _, lat2, lon2 = art.AIRPORTS[b]
    p1, p2, dl = math.radians(lat1), math.radians(lat2), math.radians(lon2 - lon1)
    bearing = math.degrees(math.atan2(math.sin(dl) * math.cos(p2), math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl))) % 360
    dist = 6371 * math.acos(min(1.0, math.sin(p1) * math.sin(p2) + math.cos(p1) * math.cos(p2) * math.cos(dl)))
    return bearing, dist


class Radar(Widget):
    """A sweeping scope centred on TLV; destinations glow as the beam passes them."""

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.angle = 0.0
        self.contacts = {code: _bearing_km("TLV", code) for code in art.AIRPORTS if code != "TLV"}

    def on_mount(self) -> None:
        self.set_interval(1 / 15, self._tick)

    def _tick(self) -> None:
        self.angle = (self.angle + 4) % 360
        self.border_subtitle = f"HDG {self.angle:03.0f}°"
        self.refresh()

    def _overlay(self, cx: float, cy: float, radius: float, width: int) -> dict[tuple[int, int], tuple[str, str]]:
        marks: dict[tuple[int, int], tuple[str, str]] = {(round(cx), round(cy)): ("✚", f"bold {INK}")}
        far = max(d for _, d in self.contacts.values())
        for code, (bearing, dist) in self.contacts.items():
            r = math.sqrt(dist / far) * 0.85 * radius
            x = round(cx + math.sin(math.radians(bearing)) * r * 2)
            y = round(cy - math.cos(math.radians(bearing)) * r)
            lag = (self.angle - bearing) % 360
            style = f"bold {ACCENT}" if lag < 140 else ACCENT_DIM
            marks[(x, y)] = ("◆", style)
            label = code if x + 4 < width else code[::-1]
            for i, ch in enumerate(label):
                lx = x + 1 + i if x + 4 < width else x - 1 - i
                marks[(lx, y)] = (ch, style if lag < 140 else LINE)
        return marks

    def render(self) -> Text:
        w, h = self.size.width, self.size.height
        cx, cy = (w - 1) / 2, (h - 1) / 2
        radius = max(1.0, min(cx / 2, cy))
        marks = self._overlay(cx, cy, radius, w)
        text = Text(no_wrap=True, overflow="crop")
        for y in range(h):
            for x in range(w):
                dx, dy = (x - cx) / 2, cy - y
                dist = math.hypot(dx, dy)
                if dist > radius + 0.6:
                    text.append(" ")
                    continue
                lag = (self.angle - math.degrees(math.atan2(dx, dy))) % 360
                glow = max(0.0, 1 - lag / 70)
                bg = f" on {RADAR_TRAIL[int(glow * (len(RADAR_TRAIL) - 1))]}" if glow > 0 else ""
                if (x, y) in marks:
                    ch, style = marks[(x, y)]
                elif lag < 5:
                    ch, style = "•", f"bold {SEA}"
                elif any(abs(dist - radius * k) < 0.5 for k in (1, 2 / 3, 1 / 3)):
                    ch, style = "·", SEA if glow > 0.5 else LINE
                elif x == round(cx) or y == round(cy):
                    ch, style = "┼" if x == round(cx) and y == round(cy) else ("┊" if x == round(cx) else "┈"), LINE
                else:
                    ch, style = " ", ""
                text.append(ch, style=(style + bg).strip() or None)
            if y < h - 1:
                text.append("\n")
        return text


class RouteMap(Widget):
    """World map with a plane flying MeowAir's routes, one after another."""

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.routes: list[tuple[str, str, str]] = list(art.SEED_ROUTES)
        self.index = 0
        self.progress = 0.0

    def on_mount(self) -> None:
        self.set_interval(1 / 12, self._tick)

    def set_routes(self, flights: list[dict[str, Any]]) -> None:
        routes = [(f["flight_no"], f["origin"], f["destination"]) for f in flights if f["origin"] in art.AIRPORTS and f["destination"] in art.AIRPORTS]
        if routes and routes != self.routes:
            self.routes, self.index, self.progress = routes, 0, 0.0

    def fly(self, origin: str, destination: str, flight_no: str) -> None:
        """Jump straight to a route, e.g. one that was just booked."""
        if origin in art.AIRPORTS and destination in art.AIRPORTS:
            self.routes.insert(self.index, (flight_no, origin, destination))
            self.progress = 0.0

    def _point(self, origin: str, destination: str, t: float) -> tuple[float, float]:
        x0, y0 = art.project(*art.AIRPORTS[origin][1:])
        x1, y1 = art.project(*art.AIRPORTS[destination][1:])
        bulge = min(3.0, math.hypot(x1 - x0, (y1 - y0) * 2) * 0.08)
        return x0 + (x1 - x0) * t, y0 + (y1 - y0) * t - math.sin(math.pi * t) * bulge

    def _tick(self) -> None:
        flight_no, origin, destination = self.routes[self.index % len(self.routes)]
        x0, y0 = art.project(*art.AIRPORTS[origin][1:])
        x1, y1 = art.project(*art.AIRPORTS[destination][1:])
        self.progress += 0.45 / max(6.0, math.hypot(x1 - x0, (y1 - y0) * 2))
        if self.progress > 1.25:
            self.index, self.progress = (self.index + 1) % len(self.routes), 0.0
        pct = min(100, int(self.progress * 100))
        phase = "LANDED" if pct >= 100 else ("CLIMB" if pct < 15 else ("DESCENT" if pct > 85 else "CRUISE"))
        self.border_subtitle = f"{flight_no} {origin} → {destination} · {phase} {pct:3d}%"
        self.refresh()

    def render(self) -> Text:
        flight_no, origin, destination = self.routes[self.index % len(self.routes)]
        pad = max(0, (self.size.width - art.MAP_WIDTH) // 2)
        top = max(0, (self.size.height - art.MAP_HEIGHT) // 2)
        marks: dict[tuple[int, int], tuple[str, str]] = {}
        t = min(1.0, self.progress)
        for i in range(121):
            s = i / 120
            x, y = self._point(origin, destination, s)
            marks[(round(x), round(y))] = ("•" if s <= t else "·", ACCENT if s <= t else ACCENT_DIM)
        for code, (_, lat, lon) in art.AIRPORTS.items():
            x, y = (round(v) for v in art.project(lat, lon))
            active = code in (origin, destination)
            marks[(x, y)] = ("◉", f"bold {ACCENT}" if active else SEA)
            label_x = x + 2 if x + 5 < art.MAP_WIDTH else x - 4
            for i, ch in enumerate(code):
                marks[(label_x + i, y)] = (ch, f"bold {INK}" if active else MUTED)
        px, py = self._point(origin, destination, t)
        marks[(round(px), round(py))] = ("✈", f"bold {INK}")
        text = Text(no_wrap=True, overflow="crop")
        text.append("\n" * top)
        for y, line in enumerate(art.MAP_LINES):
            text.append(" " * pad)
            row = line.ljust(art.MAP_WIDTH)
            for x, ch in enumerate(row):
                mark = marks.get((x, y))
                text.append(*(mark if mark else (ch, LAND)))
            text.append("\n")
        return text


class DepartureBoard(Widget):
    """Split-flap style board fed by the proxy's /flights."""

    FLAPS = string.ascii_uppercase + string.digits
    HEADER = "FLIGHT  DESTINATION  DATE    TIME   PRICE SEATS  STATUS"
    STATUS_COL = 47

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.target: list[tuple[str, str]] = [("NO SIGNAL · START THE PROXY", MUTED)]
        self.shown: list[list[str]] = [list(self.target[0][0])]

    def on_mount(self) -> None:
        self.set_interval(1 / 20, self._tick)

    def set_flights(self, flights: list[dict[str, Any]]) -> None:
        rows: list[tuple[str, str]] = []
        now = datetime.now()
        for f in sorted(flights, key=lambda f: f["departure"])[: max(1, self.size.height - 1)]:
            dep = datetime.fromisoformat(f["departure"])
            seats = f.get("seats_left", 0)
            if dep < now:
                status, color = "DEPARTED", MUTED
            elif seats <= 0:
                status, color = "SOLD OUT", RED
            elif seats <= 5:
                status, color = "LAST SEATS", AMBER
            else:
                status, color = "ON TIME", GREEN
            city = art.AIRPORTS.get(f["destination"], (f["destination"],))[0].upper()
            rows.append((f"{f['flight_no']:<7} {city:<12} {dep:%d %b} {dep:%H:%M} {f['price']:>7.0f} {seats:>5}  {status}".upper(), color))
        self.target = rows or [("NO FLIGHTS SCHEDULED", MUTED)]

    def _tick(self) -> None:
        changed = False
        while len(self.shown) < len(self.target):
            self.shown.append([])
        del self.shown[len(self.target):]
        for row, (line, _) in zip(self.shown, self.target):
            row.extend(" " * (len(line) - len(row)))
            del row[len(line):]
            for i, ch in enumerate(line):
                if row[i] != ch:
                    row[i] = ch if (random.random() < 0.3 or ch == " ") else random.choice(self.FLAPS)
                    changed = True
        if changed:
            self.refresh()

    def render(self) -> Text:
        text = Text(self.HEADER + "\n", style=f"bold {MUTED}", no_wrap=True, overflow="crop")
        for row, (line, color) in zip(self.shown, self.target):
            shown = "".join(row)
            settled = shown == line
            text.append(shown[: self.STATUS_COL], style=f"bold {AMBER if settled else INK}")
            text.append(shown[self.STATUS_COL:] + "\n", style=f"bold {color if settled else INK}")
        return text


class Marquee(Widget):
    """A one-line ticker of cat and aviation facts."""

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        facts = list(art.FACTS)
        random.shuffle(facts)
        self.tape = "   ✦   ".join(f.upper() for f in facts) + "   ✦   "
        self.pos = 0

    def on_mount(self) -> None:
        self.set_interval(1 / 10, self._tick)

    def _tick(self) -> None:
        self.pos = (self.pos + 1) % len(self.tape)
        self.refresh()

    def render(self) -> Text:
        w = self.size.width
        loop = self.tape * (w // len(self.tape) + 2)
        return Text(loop[self.pos : self.pos + w], style=f"bold {AMBER}", no_wrap=True)

