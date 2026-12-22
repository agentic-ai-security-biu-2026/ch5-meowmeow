"""Isolated DB service CRUD tests (safe standalone and under pytest alongside test_flow.py)."""
from __future__ import annotations

import contextlib
import os
import tempfile

os.environ.setdefault("MEOWMEOW_DB_KEY", os.urandom(32).hex())

from fastapi.testclient import TestClient

from meowmeow.db import connect, init_db
from meowmeow.db.server import app, get_db


@contextlib.contextmanager
def isolated_db_client():
    db_path = os.path.join(tempfile.mkdtemp(), "test_server.db")
    init_db(db_path).close()

    def _db():
        conn = connect(db_path)
        try:
            yield conn
        finally:
            conn.close()

    prev = app.dependency_overrides.copy()
    app.dependency_overrides[get_db] = _db
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(prev)


def test_flow():
    with isolated_db_client() as c:
        alice = c.post(
            "/users",
            json={
                "email": "a@x.com",
                "password": "secret1",
                "first_name": "A",
                "last_name": "A",
                "date_of_birth": "1990-01-01",
            },
        ).json()
        bob = c.post(
            "/users",
            json={
                "email": "b@x.com",
                "password": "secret2",
                "first_name": "B",
                "last_name": "B",
                "date_of_birth": "1990-01-01",
            },
        ).json()
        assert "password_hash" not in alice

        assert c.post("/login", json={"email": "a@x.com", "password": "secret1"}).json() == {"uid": alice["uid"]}
        assert c.post("/login", json={"email": "a@x.com", "password": "nope"}).status_code == 401
        assert (
            c.post(
                "/users",
                json={
                    "email": "A@X.COM",
                    "password": "secret1",
                    "first_name": "A",
                    "last_name": "A",
                    "date_of_birth": "1990-01-01",
                },
            ).status_code
            == 409
        )

        f = c.post(
            "/flights",
            json={
                "flight_no": "MM1",
                "origin": "TLV",
                "destination": "ATH",
                "departure": "2026-12-20T10:00",
                "arrival": "2026-12-20T12:00",
                "price": 180,
                "seats_total": 1,
            },
        ).json()
        card = c.post(
            f"/users/{alice['uid']}/cards",
            json={"cardholder_name": "A", "number": "4111111111111111"},
        ).json()
        assert card["card_last4"] == "1111" and "card_enc" not in card

        a_book = f"/users/{alice['uid']}/bookings"
        b = c.post(a_book, json={"flight_id": f["flight_id"], "seat": "1A", "pm_id": card["pm_id"]})
        assert b.status_code == 201 and b.json()["price_paid"] == 180  # price from flight
        assert c.get(f"/flights/{f['flight_id']}").json()["seats_left"] == 0

        # bob can't pay with alice's card; flight is full anyway
        assert (
            c.post(
                f"/users/{bob['uid']}/bookings",
                json={"flight_id": f["flight_id"], "seat": "1B", "pm_id": card["pm_id"]},
            ).status_code
            == 404
        )
        bob_card = c.post(
            f"/users/{bob['uid']}/cards",
            json={"cardholder_name": "B", "number": "5555555555554444"},
        ).json()
        full = c.post(
            f"/users/{bob['uid']}/bookings",
            json={"flight_id": f["flight_id"], "seat": "1B", "pm_id": bob_card["pm_id"]},
        )
        assert full.status_code == 409 and "full" in full.json()["detail"]
        assert c.post(a_book, json={"flight_id": 999, "seat": "2A", "pm_id": card["pm_id"]}).status_code == 404

        assert c.delete(f"/users/{alice['uid']}").status_code == 409  # has bookings
        assert c.patch(f"/users/{alice['uid']}", json={"first_name": "Al"}).json()["first_name"] == "Al"
        deleted = c.delete(f"{a_book}/{b.json()['booking_id']}")
        assert deleted.status_code == 204
        assert "content-type" not in deleted.headers and deleted.content == b"", "204 must be bodiless"
        assert c.get(a_book).json() == []


if __name__ == "__main__":
    test_flow()
    print("ok")
