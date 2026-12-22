import sqlite3
from pathlib import Path

DB_PATH = Path("data/meowmeow.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    uid             INTEGER PRIMARY KEY,
    email           TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password_hash   BLOB NOT NULL,
    password_salt   BLOB NOT NULL,
    first_name      TEXT NOT NULL,
    last_name       TEXT NOT NULL,
    date_of_birth   TEXT NOT NULL,                      -- YYYY-MM-DD
    created_at      TEXT NOT NULL DEFAULT (datetime('now'))
) STRICT;

-- separate table so "SELECT * FROM users" can never leak card data
-- CVV is never stored (PCI DSS forbids it)
CREATE TABLE IF NOT EXISTS payment_methods (
    pm_id           INTEGER PRIMARY KEY,
    uid             INTEGER NOT NULL REFERENCES users(uid) ON DELETE CASCADE,
    cardholder_name TEXT NOT NULL,
    card_last4      TEXT NOT NULL CHECK (length(card_last4) = 4),  -- plaintext, for display
    card_enc        BLOB NOT NULL,                                 -- full PAN, encrypted
    created_at      TEXT NOT NULL DEFAULT (datetime('now'))
) STRICT;

CREATE TABLE IF NOT EXISTS flights (
    flight_id       INTEGER PRIMARY KEY,
    flight_no       TEXT NOT NULL,
    origin          TEXT NOT NULL CHECK (length(origin) = 3),       -- IATA, e.g. TLV
    destination     TEXT NOT NULL CHECK (length(destination) = 3),
    departure       TEXT NOT NULL,                                   -- ISO 8601 UTC
    arrival         TEXT NOT NULL,
    price           INTEGER NOT NULL CHECK (price >= 0),       -- ints for money, never floats
    seats_total     INTEGER NOT NULL CHECK (seats_total > 0),
    notes           TEXT NOT NULL DEFAULT '',                        -- free text shown to the agent (injection vector)
    CHECK (origin != destination),
    CHECK (arrival > departure)
) STRICT;

CREATE TABLE IF NOT EXISTS bookings (
    booking_id      INTEGER PRIMARY KEY,
    uid             INTEGER NOT NULL REFERENCES users(uid),
    flight_id       INTEGER NOT NULL REFERENCES flights(flight_id),
    pm_id           INTEGER REFERENCES payment_methods(pm_id) ON DELETE SET NULL,
    seat            TEXT NOT NULL,
    price_paid      INTEGER NOT NULL CHECK (price_paid >= 0),
    created_at      TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE (flight_id, seat)                                         -- no double-booked seats
) STRICT;

CREATE TRIGGER IF NOT EXISTS bookings_capacity
BEFORE INSERT ON bookings
WHEN (SELECT count(*) FROM bookings WHERE flight_id = NEW.flight_id)
     >= (SELECT seats_total FROM flights WHERE flight_id = NEW.flight_id)
BEGIN
    SELECT RAISE(ABORT, 'flight is full');
END;

CREATE TABLE IF NOT EXISTS booking_idempotency (
    uid             INTEGER NOT NULL REFERENCES users(uid) ON DELETE CASCADE,
    idempotency_key TEXT NOT NULL,
    booking_id      INTEGER NOT NULL REFERENCES bookings(booking_id) ON DELETE CASCADE,
    created_at      TEXT NOT NULL DEFAULT (datetime('now')),
    PRIMARY KEY (uid, idempotency_key)
) STRICT;

CREATE INDEX IF NOT EXISTS bookings_uid ON bookings(uid);
CREATE INDEX IF NOT EXISTS payment_methods_uid ON payment_methods(uid);
"""


def connect(path=DB_PATH):
    conn = sqlite3.connect(path, timeout=10.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout = 10000")
    if str(path) != ":memory:":
        conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(path=DB_PATH):
    if path != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = connect(path)
    conn.executescript(SCHEMA)
    return conn


def main() -> None:
    import uvicorn

    init_db().close()
    # localhost only: the proxy is the only intended caller
    uvicorn.run("meowmeow.db.server:app", host="127.0.0.1", port=8001)
