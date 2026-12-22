"""MeowAir flight deck: a terminal admin dashboard for the local stack (`uv run meowmeow`)."""
import os
import signal


def main() -> None:
    from meowmeow.deck.app import FlightDeck

    app = FlightDeck()

    def shutdown(signum: int, _frame: object) -> None:
        """Closing the terminal (SIGHUP) or a kill (SIGTERM) must not orphan the services."""
        app.fleet.kill_all_now()
        if signum == signal.SIGHUP:
            os._exit(128 + signum)
        app.exit()

    for sig in (signal.SIGHUP, signal.SIGTERM):
        signal.signal(sig, shutdown)
    app.run()
