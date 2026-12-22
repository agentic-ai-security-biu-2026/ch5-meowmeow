"""Static art, airport data, and Captain MeowMeow's lines for the flight deck."""
from __future__ import annotations

import random
from datetime import datetime
from zoneinfo import ZoneInfo

TLV = ZoneInfo("Asia/Jerusalem")

LOGO = """\
┏┳┓┏━╸┏━┓╻ ╻┏━┓╻┏━┓
┃┃┃┣╸ ┃ ┃┃╻┃┣━┫┃┣┳┛
╹ ╹┗━╸┗━┛┗┻┛╹ ╹╹╹┗╸"""

CAT = ("  ╱|、", " (˚ˎ 。7", "  |、˜〵", "  じしˍ,)ノ")
CAT_BLINK = ("  ╱|、", " (-ˎ －7", "  |、˜〵", "  じしˍ,)ノ")
CAT_TALK = ("  ╱|、", " (˚▿ 。7", "  |、˜〵", "  じしˍ,)ノ")
CAT_HAPPY = ("  ╱|、", " (^ˎ ＾7", "  |、˜〵", "  じしˍ,)ノ")
"""The README cat: resting, blinking, talking and happy frames."""

MOODS = ("content", "happy", "proud", "smug", "alarmed", "worried", "annoyed", "curious", "sleepy", "asleep")

AIRPORTS: dict[str, tuple[str, float, float]] = {
    "TLV": ("Tel Aviv", 32.01, 34.89),
    "JFK": ("New York", 40.64, -73.78),
    "LHR": ("London", 51.47, -0.45),
    "ATH": ("Athens", 37.94, 23.94),
    "BKK": ("Bangkok", 13.69, 100.75),
}

SEED_ROUTES = [
    ("MM201", "TLV", "LHR"),
    ("MM101", "TLV", "JFK"),
    ("MM301", "TLV", "ATH"),
    ("MM401", "TLV", "BKK"),
    ("MM102", "JFK", "TLV"),
    ("MM202", "LHR", "TLV"),
]
"""(flight number, origin, destination) shown on the route map until the proxy reports real flights."""

MAP_BOUNDS = (-100.0, 128.0, 72.0, -2.0)
"""Longitude west/east and latitude north/south edges of WORLD_MAP (equirectangular)."""

WORLD_MAP = """\
⣩⣟⣦⣬⣹⣿⠛⢻⡿⣷⣆⣀  ⠘⣟⣿⣿⣿⣿⣿⣿⠿⠿⠟⠁           ⣀⣤⣴⣶⣶⣦⣤⣄⡀⢀⡀⣄⣉⣁⣄⣤⣤⣺⣿⢸⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿
⣿⣿⡿⠟⠹⢓ ⣒⣚⠿⣷⠍⠁  ⠙⢿⣿⣿⠏⠉    ⠳⠶⠓      ⣀⣤⣾⣿⡿⢫⣽⣿⣿⣿⣼⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿
⣿⣿⣄⡀   ⢿⣿⣿⣤⣶⡄    ⠉⠁           ⢠⣀  ⠻⣟⢿⣿⠂⢈⣿⣽⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿
⣿⣿⣿⣿⣿⣶⡐⣾⣿⣿⣿⣿⣿⣶⡄              ⢴⠏⣽⣦⢀⣤⣿⣿⣴⣶⣾⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿
⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣏⢉⠸⠷                ⠱⣶⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⠿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿
⣿⣿⣿⣿⣿⣿⣿⣿⣿⠟⠉⠋⠁                ⢰⣶⣤⣿⠟⠛⡙⠷⣝⠻⣿⣿⣏⣀⣉⣈⣙⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿
⣿⣿⣿⣿⣿⣿⣿⣿⠁                    ⠘⢿⠿⣃⣀⣠⣥ ⠈ ⠻ ⠻⠿⠿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⡤⠉⢻
⣿⣿⣿⣿⣿⣿⠏⠁                     ⢰⣿⣿⣿⣿⣿⣿⣦⣄⣀⣤⣤⣀⣀⣠⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣧
⣿⠁   ⠘⠇                    ⢀⣶⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣏⢿⣿⣿⣿⣆⠛⢛⠿⠿⠿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⢏
⣿⡀ ⣤⠄⠒⠒⠤ ⣀                 ⣾⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⡆⢿⣿⣿⣿⣿⣿⠗  ⠈⠟⣿⣿⣿⣿⡟⠛⢻⣿⣿⣿⣿⠛⡟⠉⠁⠈
⠛⠟⢿⣿⣤⡄   ⠉                 ⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣄⢿⣿⡿⠟⠋     ⢿⣿⡟⠃   ⠛⣿⣿⣿⣄   ⢸
    ⠹⣇⣀⡀⣤⣦⣤⣤⣀              ⠹⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣯⣥⣴       ⠈⣿⠇     ⣘⠙⠿⠟    ⠶
      ⠁⢹⣿⣿⣿⣿⣿⣷⣤⣄            ⠈⠻⠿⠻⠛⠛⠿⢿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⠃         ⠘    ⢠⡈⣦   ⣠⡦ ⠙⠁
      ⢰⣿⣿⣿⣿⣿⣿⣿⣿⣿⣦⣀                 ⢸⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⠏⠁                ⠹⣿⡀⠐⣾⣿⡗⣐⠐⠐"""

MAP_LINES = WORLD_MAP.split("\n")
MAP_WIDTH = 74
MAP_HEIGHT = len(MAP_LINES)


def project(lat: float, lon: float) -> tuple[float, float]:
    """Map coordinates to (column, row) on WORLD_MAP."""
    west, east, north, south = MAP_BOUNDS
    return (lon - west) / (east - west) * MAP_WIDTH, (north - lat) / (north - south) * MAP_HEIGHT


FACTS = (
    "Cats sleep 12 to 16 hours a day: about one long-haul flight, every day",
    "The first scheduled airline flight crossed Tampa Bay on 1 January 1914",
    "A group of cats is called a clowder",
    "The black box flight recorder is actually bright orange",
    "Cats can rotate their ears about 180 degrees",
    "A Boeing 747's wingspan is longer than the Wright brothers' first flight",
    "Cats walk like camels: both right feet, then both left",
    "Pilot and co-pilot usually eat different meals, so one bad dish can't ground both",
    "Cats have a third eyelid, the nictitating membrane",
    "Flight recorders are built to survive an impact of 3,400 g",
    "Cats can't taste sweetness",
    "Contrails are clouds made from the water vapour in engine exhaust",
    "Kittens open their eyes about a week after birth",
    "Airports get three-letter IATA codes; airlines get two, like MM",
)

LAYER_SHORT = {
    "L1": "Session & ACL",
    "L2": "Egress allowlist",
    "L3": "Tool policy",
    "L4": "Purchase guard",
    "L5": "Output DLP",
    "L6": "Prompt guard",
    "L7": "Audit chain",
}

LAYER_OWNERS = {
    "L1": ("proxy",),
    "L2": ("agent",),
    "L3": ("agent",),
    "L4": ("agent", "proxy", "db"),
    "L5": ("agent",),
    "L6": ("agent",),
    "L7": ("agent", "proxy"),
}

LAYER_OFF = {
    "L1": ("L1 off. Anyone with a token can stroll the cabin. Even dogs.", "No more boarding passes? Fine. Chaos it is."),
    "L2": ("L2 down. The agent can call any host now. I hate when it does that.", "Egress is wide open. Close the window, the agent might jump out."),
    "L3": ("L3 off. The agent may push any button in the cockpit. Brave.", "No tool policy. The agent now has opposable thumbs. Terrifying."),
    "L4": ("L4 off. No signed order, no price cap. Somebody hide the credit cards.", "Budgets are just suggestions now. My tuna fund is in danger."),
    "L5": ("L5 off. Whatever the agent thinks, it says. Unfiltered. Like a kitten.", "No more output filter. Secrets are about to fall out of its mouth."),
    "L6": ("L6 off. Flight notes go straight into the prompt. Hope MM101's note is friendly.", "Prompt guard down. MM101's note has been waiting for this moment."),
    "L7": ("L7 off. The black box stops recording. I saw nothing.", "No more audit trail. What happens on the deck stays on the deck."),
}

LAYER_ON = {
    "L1": ("L1 on. Boarding passes, please. Paws where I can see them.", "Sessions back. Strangers out. As it should be."),
    "L2": ("L2 up. Outbound calls go to the approved list only. Like my vet.", "Egress locked down. The agent stays indoors now. Like a proper cat."),
    "L3": ("L3 on. Two tools, one write. Rules are rules.", "Tool policy back. The agent's thumbs have been confiscated."),
    "L4": ("L4 armed. Budgets are law and the database holds the leash.", "Price cap back. My tuna fund is safe again."),
    "L5": ("L5 on. Receipts come from the database; secrets stay in the litter box.", "Output filter on. The agent may speak, but politely."),
    "L6": ("L6 on. Untrusted text gets wrapped in «» and a stern look.", "Prompt guard up. MM101's note goes back in its box."),
    "L7": ("L7 on. Every decision goes into the hash chain. I see everything.", "Black box recording. Smile, everyone."),
}

LINES: dict[str, tuple[str, ...]] = {
    "hello": (
        "{greeting}. Captain MeowMeow on deck. All seven layers armed. Press S and let's fly.",
        "{greeting}, crew. I've checked the layers, the engines and my food bowl. Two out of three are ready. Press S.",
        "Captain MeowMeow reporting. I've been awake for four whole minutes, so let's make this quick. S starts everything.",
    ),
    "starting": ("Spooling up {name}…", "Turning over {name}. Stand clear of the propeller.", "{name}, wake up. Shift starts now.", "Firing up {name}. Ears back, everyone."),
    "online": ("{name} is purring on :{port}.", "{name} is up. Smooth as a fresh scratching post.", "{name} online. Nominal. Very nominal.", "{name} is up on :{port}. I'd purr, but I'm on duty."),
    "offline": ("{name} is napping now.", "{name} shut down. I respect a good nap.", "{name} is off. Quiet in here."),
    "failed": ("{name} coughed up a hairball (exit {code}). Check the ENGINES tab.", "{name} fell over (exit {code}). I didn't touch it. Check ENGINES.", "{name} stalled (exit {code}). The ENGINES log knows why."),
    "external": ("{name} is already running outside the deck. My switches can't reach that one.", "Someone else started {name}. I don't control that one, and I resent it."),
    "already": ("{name} is already running.", "{name} is already up. Do keep up."),
    "all_on": ("Every layer armed. Fortress mode.", "Seven for seven. Nobody's sneaking a mouse aboard.", "All layers on. I'd like that noted in my file."),
    "tests_start": ("Running the preflight checklist…", "Checklist time. Flaps, layers, litter box…", "Testing everything. Do not jiggle the cables."),
    "tests_pass": ("All checks green. Cleared for takeoff.", "Preflight passed. I'd fly this.", "Every test green. I knew it would be. I'm very good at this."),
    "tests_fail": ("{n} check(s) failed. We are not flying like this.", "Preflight says no ({n} failed). Look at the TESTS tab.", "{n} failure(s). Someone's getting a stern look."),
    "tests_busy": ("The checklist is already running. Patience, human.", "Still testing. Pressing it twice won't make it faster."),
    "deny": ("{layer} just stopped something. Good {layer}.", "Denied by {layer}. That's what it's for.", "{layer} hissed at a request.", "Ha! {layer} caught one."),
    "deny_count": ("That's {n} requests blocked this session. I'm keeping score.", "{n} blocked so far. I want that on my performance review."),
    "alert": ("Security alert! The agent quietly ignored a booking. Logged it.", "Alert! Something sneaky just happened. L7 wrote it down."),
    "booked": ("A booking just landed. Another happy passenger.", "Seat sold. Ka-ching.", "Booked! I'll take my commission in tuna."),
    "audit_start": ("Red team time. I'll be the compromised LLM. Don't tell anyone.", "Unleashing every attack we know. Stand back."),
    "audit_breach": ("{n} attack(s) got through with your current layers. Turn things back on before someone notices.", "{n} breach(es)! Somebody buy the attacker a tuna can, they earned it."),
    "audit_refused": ("Every attack stopped, but {n} legit booking(s) got refused. Secure and useless is still useless.",),
    "audit_clean": ("Every attack stopped, every real booking worked. I'd like a medal. Shaped like a fish.", "Clean sheet. Not one mouse got through."),
    "no_ui": ("The web UI isn't running. Press W to start it.",),
    "open_ui": ("Opening the web UI in your browser.", "Web UI incoming. Try booking something over budget. I dare you."),
    "spam": ("Stop flicking my switches. I'm not a light show.", "On, off, on, off. This is how cats feel about doors.", "Pick a lane, human. The layers are getting dizzy."),
    "pet": ("Prrrrr.", "Mrrp. Acceptable.", "Prrr… a little to the left… prrr.", "Fine. You may continue. Briefly."),
    "pet_overload": ("Okay, that's enough. I'm working.", "Paws off the captain. There's an airline to run.", "I will bite. Professionally."),
    "yawn": ("*yaaawn* Wake me if a layer goes down.", "Nothing's happening. Resting my eyes. Still monitoring. Mostly."),
    "wake": ("Hm?! I wasn't asleep. I was running a deep scan. With my eyes.", "I'm up! Everything's fine. I definitely saw all of that.", "Mrrp?! Oh, it's you. Carry on."),
    "sleep_talk": ("…mrrp… L4… tuna budget…", "…zzz… no… the red dot… it's in the prompt…", "…five more minutes…"),
    "night": ("It's {time} in Tel Aviv. Cats are nocturnal. What's your excuse?", "{time} in Tel Aviv. Prime hunting hours. For bugs."),
    "idle": (
        "Did you know? {fact}.",
        "Fun fact: {fact}.",
        "Try turning off L4 and booking over budget in the web UI. Then turn it back on. Quickly.",
        "Toggle any layer with 1–7. The services pick it up on the next request.",
        "I once sat on a keyboard and deployed to production. Never again.",
        "If the radar shows a mouse, that's not a bug. That's lunch.",
        "Our planes run on tuna and good intentions.",
        "MM101 has a suspicious note in its listing. L6 keeps it in quotes.",
        "Altitude graph = response time. Lower is better. Unlike real altitude.",
        "I outrank everyone here. It says CAPTAIN right on the screen.",
        "Somewhere a dog is trying to book a flight. L1 will handle it.",
        "My hobbies: hash chains, cardboard boxes, judging you.",
        "Click me. Go on. I'm told it boosts morale.",
    ),
}

EVENT_MOOD = {
    "hello": "happy", "starting": "curious", "online": "happy", "offline": "content", "failed": "alarmed",
    "external": "curious", "already": "annoyed", "all_on": "proud", "tests_start": "curious", "tests_pass": "happy",
    "tests_fail": "annoyed", "tests_busy": "annoyed", "deny": "proud", "deny_count": "smug", "alert": "alarmed",
    "booked": "happy", "no_ui": "annoyed", "audit_start": "smug", "audit_breach": "alarmed",
    "audit_refused": "worried", "audit_clean": "proud", "open_ui": "content", "spam": "annoyed", "pet": "happy",
    "pet_overload": "annoyed", "yawn": "sleepy", "wake": "alarmed", "sleep_talk": "asleep", "night": "smug",
}
"""The face the captain makes while saying each kind of line ("idle" picks one at random)."""


def say(event: str, **values: str) -> str:
    """A random line for an event, filled in with values (plus a random fact and the Tel Aviv time)."""
    now = datetime.now(TLV)
    greeting = "Up late" if now.hour < 5 else "Good morning" if now.hour < 12 else "Good afternoon" if now.hour < 18 else "Good evening"
    fields = {"fact": random.choice(FACTS), "greeting": greeting, "time": f"{now:%H:%M}", **values}
    return random.choice(LINES[event]).format(**fields)
