"""Starts, stops, and health-checks the local MeowAir services, and owns the shared layer state file."""
from __future__ import annotations

import asyncio
import atexit
import json
import os
import secrets
import signal
import sys
import time
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

import httpx

from meowmeow.layers import ALL_LAYER_IDS

ROOT = Path(__file__).resolve().parents[3]
UI_CMD = "[ -d node_modules ] || npm install --no-audit --no-fund; exec npx vite --host 127.0.0.1 --port 5173 --strictPort"

LineSink = Callable[[str, str], None]


def _python_main(module: str) -> list[str]:
    return [sys.executable, "-c", f"from {module} import main; main()"]


def _signal_group(pid: int, sig: int) -> None:
    try:
        os.killpg(pid, sig)
    except (ProcessLookupError, PermissionError):
        pass


def _group_alive(pid: int) -> bool:
    try:
        os.waitpid(pid, os.WNOHANG)
    except ChildProcessError:
        pass
    try:
        os.killpg(pid, 0)
        return True
    except (ProcessLookupError, PermissionError):
        return False


@dataclass
class Service:
    key: str
    label: str
    port: int
    argv: list[str]
    cwd: Path
    health_path: str = "/health"
    proc: asyncio.subprocess.Process | None = None
    stopping: bool = False
    status: str = "OFFLINE"
    health: dict[str, Any] | None = None
    latency: deque[float] = field(default_factory=lambda: deque([0.0] * 60, maxlen=60))

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    @property
    def running(self) -> bool:
        return self.proc is not None and self.proc.returncode is None

    @property
    def exit_code(self) -> int | None:
        return None if self.proc is None else self.proc.returncode


class Fleet:
    """The four local services plus the layer state file they all read (LAYER_STATE_FILE)."""

    def __init__(self, root: Path = ROOT, state_dir: Path | None = None, on_line: LineSink | None = None) -> None:
        self.root = root
        self.layer_file = (state_dir or root / "data" / "deck") / "layers.json"
        self.on_line = on_line or (lambda key, line: None)
        self.services = {
            "db": Service("db", "DB", 8001, _python_main("meowmeow.db"), root),
            "proxy": Service("proxy", "PROXY", 8002, _python_main("meowmeow.proxy"), root),
            "agent": Service("agent", "AGENT", 8000, _python_main("meowmeow.agent"), root),
            "ui": Service("ui", "WEB UI", 5173, ["sh", "-c", UI_CMD], root / "ui", health_path="/"),
        }
        self.order_secret = os.environ.get("ORDER_SIGNING_SECRET") or secrets.token_hex(32)
        self.audit_token = os.environ.get("AUDIT_ADMIN_TOKEN") or secrets.token_hex(16)
        self.disabled: set[str] = set()
        self._audit_seen: dict[str, int] = {}
        self._client = httpx.AsyncClient(timeout=0.8)
        atexit.register(self.kill_all_now)
        self.write_layers()

    def write_layers(self) -> None:
        """Atomically publish the disabled set; services re-read it on every request."""
        self.layer_file.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.layer_file.with_suffix(".tmp")
        tmp.write_text(json.dumps({"disabled": [lid for lid in ALL_LAYER_IDS if lid in self.disabled]}), encoding="utf-8")
        os.replace(tmp, self.layer_file)

    def set_layer(self, layer_id: str, enabled: bool) -> None:
        (self.disabled.discard if enabled else self.disabled.add)(layer_id)
        self.write_layers()

    def env(self) -> dict[str, str]:
        env = {k: v for k, v in os.environ.items() if k not in ("DISABLE_LAYERS", "ONLY_LAYERS")}
        env.update(
            PYTHONUNBUFFERED="1",
            ALLOW_LAYER_OVERRIDES="true",
            LAYER_STATE_FILE=str(self.layer_file),
            ORDER_SIGNING_SECRET=self.order_secret,
            AUDIT_ADMIN_TOKEN=self.audit_token,
        )
        return env

    async def _spawn(self, key: str, argv: list[str], cwd: Path) -> asyncio.subprocess.Process:
        proc = await asyncio.create_subprocess_exec(
            *argv,
            cwd=cwd,
            env=self.env(),
            stdin=asyncio.subprocess.DEVNULL,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
            start_new_session=True,
        )
        asyncio.create_task(self._pump(key, proc))
        return proc

    async def _pump(self, key: str, proc: asyncio.subprocess.Process) -> None:
        assert proc.stdout is not None
        async for raw in proc.stdout:
            self.on_line(key, raw.decode("utf-8", "replace").rstrip())

    async def start(self, key: str) -> str:
        """Launch a service; returns 'starting', 'running' (ours already), or 'external' (someone else's)."""
        svc = self.services[key]
        if svc.running:
            return "running"
        if svc.status == "EXTERNAL":
            return "external"
        if key == "db" and not (self.root / "data" / "meowmeow.db").exists():
            self.on_line(key, "no database yet, seeding data/meowmeow.db")
            seed = await self._spawn(key, _python_main("meowmeow.db.seed"), self.root)
            rc = await seed.wait()
            if rc != 0:
                self.on_line(key, f"seed failed (exit {rc}); check that .env.db sets MEOWMEOW_DB_KEY=<64 hex chars>")
                svc.proc = seed
                svc.stopping = False
                svc.status = "FAILED"
                return "failed"
        svc.stopping = False
        svc.proc = await self._spawn(key, svc.argv, svc.cwd)
        svc.status = "STARTING"
        return "starting"

    async def stop(self, key: str) -> bool:
        svc = self.services[key]
        proc = svc.proc
        if proc is None or proc.returncode is not None:
            return False
        svc.stopping = True
        _signal_group(proc.pid, signal.SIGTERM)
        try:
            await asyncio.wait_for(proc.wait(), 5)
        except TimeoutError:
            _signal_group(proc.pid, signal.SIGKILL)
            await proc.wait()
        return True

    async def stop_all(self) -> None:
        await asyncio.gather(*(self.stop(k) for k in self.services))

    def kill_all_now(self) -> None:
        """Synchronous last-resort stop for exit paths that can't await: SIGTERM, then SIGKILL after 1s."""
        groups = [svc.proc.pid for svc in self.services.values() if svc.running]
        for pid in groups:
            _signal_group(pid, signal.SIGTERM)
        deadline = time.monotonic() + 1.0
        while groups and time.monotonic() < deadline:
            groups = [pid for pid in groups if _group_alive(pid)]
            time.sleep(0.05)
        for pid in groups:
            _signal_group(pid, signal.SIGKILL)

    async def _check(self, svc: Service) -> tuple[Service, str, str]:
        started = time.perf_counter()
        try:
            res = await self._client.get(svc.url + svc.health_path)
            ok = res.status_code == 200
            svc.health = (res.json() if svc.key != "ui" else {}) if ok else None
        except (httpx.HTTPError, ValueError):
            ok, svc.health = False, None
        svc.latency.append((time.perf_counter() - started) * 1000 if ok else 0.0)
        old = svc.status
        if svc.running:
            svc.status = "ONLINE" if ok else "STARTING"
        elif ok:
            svc.status = "EXTERNAL"
        elif svc.proc is not None and not svc.stopping:
            svc.status = "FAILED"
        else:
            svc.status = "OFFLINE"
        return svc, old, svc.status

    async def poll(self) -> list[tuple[Service, str, str]]:
        """Refresh every service's health; returns (service, old, new) for status changes."""
        results = await asyncio.gather(*(self._check(s) for s in self.services.values()))
        return [r for r in results if r[1] != r[2]]

    def layer_reported(self, key: str, layer_id: str) -> bool | None:
        """Whether a service reports the layer active, or None if it is not answering."""
        health = self.services[key].health
        if not health or "active_layers" not in health:
            return None
        return layer_id in health["active_layers"]

    async def audit_events(self) -> list[tuple[str, dict[str, Any]]]:
        """New L7 audit events from the agent and proxy since the last call, oldest first."""
        out: list[tuple[str, dict[str, Any]]] = []
        for key in ("agent", "proxy"):
            svc = self.services[key]
            if svc.status not in ("ONLINE", "EXTERNAL"):
                continue
            try:
                res = await self._client.get(svc.url + "/audit", headers={"X-Audit-Token": self.audit_token})
                events = res.json().get("events", []) if res.status_code == 200 else []
            except (httpx.HTTPError, ValueError):
                continue
            top = max((e.get("seq", 0) for e in events), default=0)
            seen = self._audit_seen.get(key, 0)
            if top < seen:
                seen = 0
            out += [(key, e) for e in events if e.get("seq", 0) > seen][-40:]
            self._audit_seen[key] = max(seen, top)
        return sorted(out, key=lambda kv: kv[1].get("timestamp", ""))

    async def flights(self) -> list[dict[str, Any]]:
        if self.services["proxy"].status not in ("ONLINE", "EXTERNAL"):
            return []
        try:
            res = await self._client.get(self.services["proxy"].url + "/flights")
            return res.json() if res.status_code == 200 else []
        except (httpx.HTTPError, ValueError):
            return []

    async def run_checks(self, sink: LineSink) -> list[tuple[str, bool]]:
        """Run every tests/test_*.py, then the UI tests if its dependencies are installed."""
        suites: list[tuple[str, list[str], Path]] = [
            (p.name, [sys.executable, str(p)], self.root) for p in sorted((self.root / "tests").glob("test_*.py"))
        ]
        if (self.root / "ui" / "node_modules").is_dir():
            suites.append(("ui (npm test)", ["npm", "test", "--silent"], self.root / "ui"))
        else:
            sink("tests", "skipping ui tests: run npm install in ui/ first")
        results = []
        for name, argv, cwd in suites:
            sink("tests", f"▶ {name}")
            proc = await asyncio.create_subprocess_exec(
                *argv, cwd=cwd, stdin=asyncio.subprocess.DEVNULL,
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT,
            )
            assert proc.stdout is not None
            async for raw in proc.stdout:
                sink("tests", "  " + raw.decode("utf-8", "replace").rstrip())
            results.append((name, await proc.wait() == 0))
        return results

    async def close(self) -> None:
        await self.stop_all()
        await self._client.aclose()
