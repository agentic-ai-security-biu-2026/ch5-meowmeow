"""Captain MeowMeow: the deck's cat, with moods, idle habits, a sleep cycle, petting, and a live camera."""
from __future__ import annotations

import random
import textwrap
import time
from collections import deque
from dataclasses import dataclass
from datetime import datetime

from rich.cells import cell_len
from rich.text import Text
from textual import events
from textual.widget import Widget

from meowmeow.deck import art
from meowmeow.deck.widgets import ACCENT, AMBER, INK, MUTED, NAVY, RED, SEA

FPS = 30
CAMERA_BG = "#12303c"
DROWSY_AFTER = 75.0
DOZE_OFF_AFTER = 15.0
TYPING_SPEED = {"sleepy": 0.5, "asleep": 0.4, "alarmed": 1.6, "happy": 1.2}


@dataclass
class Particle:
    """A glyph drifting around the face; x/y are relative to the face's top-left corner."""

    char: str
    color: str
    x: float
    y: float
    vx: float
    vy: float
    life: int


class CatCaptain(Widget):
    """Queues lines with a mood, types them out, and keeps the cat alive in between."""

    def __init__(self, **kwargs: object) -> None:
        super().__init__(**kwargs)
        now = time.monotonic()
        self.queue: deque[tuple[str, str]] = deque(maxlen=4)
        self.message = ""
        self.typed = 0.0
        self.since = 0.0
        self.frame = 0
        self.mood = "content"
        self.mood_until = 0.0
        self.last_activity = now
        self.drowsy = False
        self.drowsy_since = 0.0
        self.asleep = False
        self.gaze = 0
        self.gaze_until = now + 3
        self.blink_until = 0.0
        self.next_blink = now + 2
        self.next_zzz = 0.0
        self.next_fx = 0.0
        self.next_sleep_talk = 0.0
        self.pets: deque[float] = deque(maxlen=12)
        self.last_purr = 0.0
        self.grumpy_until = 0.0
        self.particles: list[Particle] = []

    def on_mount(self) -> None:
        self.set_interval(1 / FPS, self._tick)

    def say(self, line: str, mood: str = "content") -> None:
        self.queue.append((line, mood))

    def interrupt(self, line: str, mood: str) -> None:
        """React right away to the user, dropping whatever he was about to say."""
        self.queue.clear()
        self.message, self.typed, self.since = line, 0.0, time.monotonic()
        self.feel(mood, max(4.0, len(line) / 20 + 3))

    def feel(self, mood: str, seconds: float) -> None:
        self.mood, self.mood_until = mood, time.monotonic() + seconds

    def look(self, direction: int, seconds: float = 2.5) -> None:
        """Glance toward a panel: -1 left, 1 right."""
        self.gaze, self.gaze_until = max(-1, min(1, direction)), time.monotonic() + seconds

    def poke(self) -> None:
        """The user did something; a sleeping captain startles awake."""
        self.last_activity = time.monotonic()
        self.drowsy = False
        if self.asleep:
            self.asleep = False
            self.particles = [p for p in self.particles if p.char not in "zZ"]
            self.feel("alarmed", 1.5)
            self._emit("!", RED, 8, -1, 0, 0, 30)
            self.interrupt(art.say("wake"), "alarmed")

    def on_click(self, event: events.Click) -> None:
        now = time.monotonic()
        self.poke()
        if now < self.grumpy_until:
            self.feel("annoyed", self.grumpy_until - now)
            return
        self.pets.append(now)
        for _ in range(3):
            self._emit("♥", ACCENT, 8 + random.uniform(-5, 5), 0, random.uniform(-0.04, 0.04), random.uniform(-0.09, -0.05), 40)
        if sum(now - t < 8 for t in self.pets) >= 7:
            self.pets.clear()
            self.grumpy_until = now + 8
            self.interrupt(art.say("pet_overload"), "annoyed")
        elif now - self.last_purr > 2.5:
            self.last_purr = now
            self.interrupt(art.say("pet"), "happy")

    def _emit(self, char: str, color: str, x: float, y: float, vx: float, vy: float, life: int) -> None:
        self.particles.append(Particle(char, color, x, y, vx, vy, life))

    def current_mood(self) -> str:
        if time.monotonic() < self.mood_until:
            return self.mood
        return "asleep" if self.asleep else "sleepy" if self.drowsy else "content"

    def _talking(self) -> bool:
        return self.typed < len(self.message)

    def _tick(self) -> None:
        now = time.monotonic()
        self.frame += 1
        self._live_cycle(now)
        self._speak(now)
        self._habits(now)
        self._effects(now)
        for p in self.particles:
            p.x, p.y, p.life = p.x + p.vx, p.y + p.vy, p.life - 1
        self.particles = [p for p in self.particles if p.life > 0]
        self.refresh()

    def _live_cycle(self, now: float) -> None:
        idle = now - self.last_activity
        quiet = not self.queue and not self._talking()
        if not self.drowsy and not self.asleep and idle > DROWSY_AFTER and quiet:
            self.drowsy, self.drowsy_since = True, now
            self.say(art.say("yawn"), "sleepy")
        elif self.drowsy and now - self.drowsy_since > DOZE_OFF_AFTER and quiet:
            self.asleep, self.drowsy = True, False
            self.next_sleep_talk = now + random.uniform(20, 40)

    def _speak(self, now: float) -> None:
        if self.queue and not self._talking() and now - self.since > (1.2 if len(self.queue) > 1 else 2.5):
            self.message, mood = self.queue.popleft()
            self.typed, self.since = 0.0, now
            self.feel(mood, max(4.0, len(self.message) / 20 + 3))
            if mood == "alarmed":
                self._emit("!", RED, 8, -1, 0, 0, 30)
        elif not self.queue and not self._talking() and not self.asleep and now - self.since > 35:
            event = "night" if datetime.now(art.TLV).hour < 5 and random.random() < 0.3 else "idle"
            self.say(art.say(event), art.EVENT_MOOD.get(event) or random.choice(("content", "curious", "smug", "proud")))
        elif self.asleep and now > self.next_sleep_talk and not self._talking():
            self.next_sleep_talk = now + random.uniform(30, 60)
            self.say(art.say("sleep_talk"), "asleep")
        if self._talking():
            self.typed += TYPING_SPEED.get(self.current_mood(), 1.0)
            self.since = now

    def _habits(self, now: float) -> None:
        if now >= self.next_blink:
            self.blink_until = now + 0.12
            self.next_blink = now + (0.3 if random.random() < 0.25 else random.uniform(2.0, 6.0))
        if now >= self.gaze_until:
            self.gaze = random.choice((0, 0, 0, -1, 1))
            self.gaze_until = now + random.uniform(2.0, 6.0)

    def _effects(self, now: float) -> None:
        mood = self.current_mood()
        if mood == "asleep" and now >= self.next_zzz:
            self.next_zzz = now + 1.3
            self._emit(random.choice("zZ"), SEA, 11, 0, 0.04, -0.035, 70)
        elif now >= self.next_fx:
            self.next_fx = now + random.uniform(1.2, 2.2)
            if mood == "worried":
                self._emit("•", SEA, 10, 1, 0, 0.04, 40)
            elif mood in ("happy", "proud"):
                self._emit(random.choice("♪♫✦"), AMBER, random.choice((-1, 12)), 2, random.uniform(-0.04, 0.04), -0.04, 45)

    def _small_cat(self) -> tuple[str, ...]:
        mood = self.current_mood()
        if mood in ("asleep", "sleepy") or time.monotonic() < self.blink_until:
            return art.CAT_BLINK
        if self._talking() and (self.frame // 3) % 2:
            return art.CAT_TALK
        return art.CAT_HAPPY if mood in ("happy", "proud") else art.CAT

    def _typed_lines(self, width: int) -> list[str]:
        remaining, out = int(self.typed), []
        for line in textwrap.wrap(self.message, width) or [""]:
            out.append(line[:remaining].ljust(width))
            remaining = max(0, remaining - len(line) - 1)
        return out

    def _chyron(self) -> Text:
        """News-style lower third with the captain's current mood."""
        width = self.size.width
        dot = "●" if (self.frame // 15) % 2 else " "
        text = Text(no_wrap=True, overflow="crop")
        text.append(f" {dot} LIVE ", style="bold #ffffff on #c8102e")
        text.append(" MEOWMEOW REACTION".ljust(max(0, width - 8)), style=f"bold {NAVY} on #f4f6f8")
        text.append("\n")
        text.append(f" CAPT. MEOWMEOW · MOOD: {self.current_mood().upper()}".ljust(width), style=f"bold {INK} on #1b3a5c")
        return text

    def _camera(self, height: int) -> Text:
        """The cat framed like a live studio shot, with particles drawn over the shot."""
        width = self.size.width
        bg = f" on {CAMERA_BG}"
        grid = [[(" ", bg.strip())] * width for _ in range(height)]
        rec = f" {'●' if (self.frame // 15) % 2 else ' '} REC"
        for y, (left_corner, right_corner) in ((0, ("┌─", "─┐")), (height - 1, ("└─", "─┘"))):
            for i, ch in enumerate(left_corner):
                grid[y][i] = (ch, MUTED + bg)
            for i, ch in enumerate(right_corner):
                grid[y][width - 2 + i] = (ch, MUTED + bg)
        for i, ch in enumerate(rec):
            grid[0][2 + i] = (ch, f"bold {RED}" + bg)
        for i, ch in enumerate("CAM 2"):
            grid[0][width - 8 + i] = (ch, MUTED + bg)

        cat = self._small_cat()
        mood = self.current_mood()
        excited = self._talking() and mood in ("happy", "proud", "alarmed")
        bob = (self.frame // 6) % 2 if excited else (self.frame // 45) % 2 if mood == "asleep" else 0
        left = (width - max(cell_len(line) for line in cat)) // 2 + (0 if mood == "asleep" else self.gaze)
        top = max(1, (height - len(cat)) // 2 + bob)
        for row, line in enumerate(cat):
            y, x = top + row, left
            if y >= height - 1:
                break
            for ch in line:
                if x >= width:
                    break
                grid[y][x] = (ch, f"bold {INK}" + bg)
                x += 1
                if cell_len(ch) == 2 and x < width:
                    grid[y][x] = ("", "")
                    x += 1
        for p in self.particles:
            x, y = round(left + p.x), round(top + p.y)
            if 0 < y < height - 1 and 0 <= x < width and grid[y][x][0] == " ":
                grid[y][x] = (p.char, f"bold {p.color}" + bg)
        text = Text(no_wrap=True, overflow="crop")
        for row in grid:
            for ch, style in row:
                if ch:
                    text.append(ch, style=style)
            text.append("\n")
        return text

    def _render_beside(self) -> Text:
        """Short panels: bubble on the left, the small cat on the right, above the chyron."""
        width = max(10, self.size.width - 18)
        lines = self._typed_lines(width)
        rows = ["╭" + "─" * (width + 2) + "╮"] + [f"│ {line} │" for line in lines] + ["╰" + "─" * (width + 2) + "╯"]
        cat = self._small_cat()
        height = max(len(rows), len(cat))
        rows = [" " * (width + 4)] * (height - len(rows)) + rows
        cat_rows = [""] * (height - len(cat)) + list(cat)
        text = Text(no_wrap=True, overflow="crop")
        text.append("\n" * max(0, self.size.height - height - 2))
        for i, (bubble, cat_line) in enumerate(zip(rows, cat_rows)):
            text.append(bubble, style=f"bold {INK}" if bubble.startswith("│") else ACCENT)
            text.append(("╴ " if i == height - 3 else "  "), style=ACCENT)
            text.append(cat_line + "\n", style=f"bold {INK}")
        text.append_text(self._chyron())
        return text

    def render(self) -> Text:
        width = max(12, min(48, self.size.width - 4))
        lines = textwrap.wrap(self.message, width) or [""]
        camera = self.size.height - len(lines) - 5
        if camera < len(art.CAT) + 2:
            return self._render_beside()
        tail = (self.size.width - 2) // 2
        text = Text(no_wrap=True, overflow="crop")
        text.append("╭" + "─" * (width + 2) + "╮\n", style=ACCENT)
        for line in self._typed_lines(width):
            text.append("│ ", style=ACCENT)
            text.append(line, style=f"bold {INK}")
            text.append(" │\n", style=ACCENT)
        text.append("╰" + "─" * (tail - 1) + "┬" + "─" * max(0, width + 2 - tail) + "╯\n", style=ACCENT)
        text.append_text(self._camera(camera))
        text.append_text(self._chyron())
        return text
