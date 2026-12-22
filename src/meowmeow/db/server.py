import sqlite3

from fastapi import Depends, FastAPI, HTTPException, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from meowmeow.db import connect
from meowmeow.db.crypto import encrypt, hash_password, verify_password
from meowmeow.hooks import Constraints, DbCtx, run
from meowmeow.layers import active_layer_ids, service_layer_report

app = FastAPI(title="meowmeow db")


@app.get("/health")
def health():
    return {
        "status": "healthy",
        **service_layer_report("db", ["L4"]),
    }

USER_COLS = "uid, email, first_name, last_name, date_of_birth, created_at"
CARD_COLS = "pm_id, uid, cardholder_name, card_last4, created_at"
DATE = r"^\d{4}-\d{2}-\d{2}$"
IATA = r"^[A-Z]{3}$"


def get_db():
    conn = connect()
    try:
        yield conn
    finally:
        conn.close()


@app.exception_handler(sqlite3.IntegrityError)
def integrity_error(_, e):
    return JSONResponse({"detail": str(e)}, status_code=409)


def one(row):
    if row is None:
        raise HTTPException(404)
    return dict(row)


def update(conn, table, key, key_val, fields: BaseModel):
    data = fields.model_dump(exclude_unset=True)
    if not data:
        raise HTTPException(400, "nothing to update")
    sets = ", ".join(f"{col} = ?" for col in data)
    prev_isolation = conn.isolation_level
    conn.isolation_level = None
    conn.execute("BEGIN IMMEDIATE")
    try:
        cur = conn.execute(f"UPDATE {table} SET {sets} WHERE {key} = ?", (*data.values(), key_val))
        if cur.rowcount == 0:
            raise HTTPException(404)
        conn.execute("COMMIT")
    except BaseException:
        if conn.in_transaction:
            conn.execute("ROLLBACK")
        raise
    finally:
        conn.isolation_level = prev_isolation


class UserIn(BaseModel):
    email: str = Field(max_length=254, pattern=r"^[^@\s]+@[^@\s]+$")
    password: str = Field(min_length=6, max_length=128)
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    date_of_birth: str = Field(pattern=DATE)

class UserPatch(BaseModel):
    email: str | None = Field(None, max_length=254, pattern=r"^[^@\s]+@[^@\s]+$")
    first_name: str | None = Field(None, min_length=1, max_length=100)
    last_name: str | None = Field(None, min_length=1, max_length=100)
    date_of_birth: str | None = Field(None, pattern=DATE)


class Login(BaseModel):
    email: str
    password: str


@app.post("/users", status_code=201)
def create_user(u: UserIn, conn=Depends(get_db)):
    pw_hash, salt = hash_password(u.password)
    with conn:
        uid = conn.execute(
            "INSERT INTO users (email, password_hash, password_salt, first_name, last_name, date_of_birth)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (u.email, pw_hash, salt, u.first_name, u.last_name, u.date_of_birth),
        ).lastrowid
    return get_user(uid, conn)


@app.get("/users")
def list_users(conn=Depends(get_db)):
    return [dict(r) for r in conn.execute(f"SELECT {USER_COLS} FROM users")]


@app.get("/users/{uid}")
def get_user(uid: int, conn=Depends(get_db)):
    return one(conn.execute(f"SELECT {USER_COLS} FROM users WHERE uid = ?", (uid,)).fetchone())


@app.patch("/users/{uid}")
def patch_user(uid: int, u: UserPatch, conn=Depends(get_db)):
    update(conn, "users", "uid", uid, u)
    return get_user(uid, conn)


@app.delete("/users/{uid}", status_code=204, response_class=Response)
def delete_user(uid: int, conn=Depends(get_db)):
    with conn:  # fails with 409 while the user has bookings
        if conn.execute("DELETE FROM users WHERE uid = ?", (uid,)).rowcount == 0:
            raise HTTPException(404)


@app.post("/login")
def login(body: Login, conn=Depends(get_db)):
    row = conn.execute(
        "SELECT uid, password_hash, password_salt FROM users WHERE email = ?", (body.email,)
    ).fetchone()
    if row is None or not verify_password(body.password, row["password_hash"], row["password_salt"]):
        raise HTTPException(401, "bad email or password")  # same error either way
    return {"uid": row["uid"]}



class FlightIn(BaseModel):
    flight_no: str = Field(min_length=1, max_length=10)
    origin: str = Field(pattern=IATA)
    destination: str = Field(pattern=IATA)
    departure: str  # ISO 8601, e.g. 2026-12-20T09:00
    arrival: str
    price: int = Field(ge=0)
    seats_total: int = Field(gt=0)
    notes: str = Field("", max_length=1000)


class FlightPatch(BaseModel):
    departure: str | None = None
    arrival: str | None = None
    price: int | None = Field(None, ge=0)
    seats_total: int | None = Field(None, gt=0)
    notes: str | None = Field(None, max_length=1000)


@app.post("/flights", status_code=201)
def create_flight(f: FlightIn, conn=Depends(get_db)):
    with conn:
        fid = conn.execute(
            "INSERT INTO flights (flight_no, origin, destination, departure, arrival, price, seats_total, notes)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (f.flight_no, f.origin, f.destination, f.departure, f.arrival, f.price, f.seats_total, f.notes),
        ).lastrowid
    return get_flight(fid, conn)


@app.get("/flights")
def search_flights(origin: str | None = None, destination: str | None = None, date: str | None = None,
                   max_price: float | None = None, conn=Depends(get_db)):
    rows = conn.execute(
        "SELECT f.*, f.seats_total - (SELECT count(*) FROM bookings b WHERE b.flight_id = f.flight_id) AS seats_left"
        " FROM flights f"
        " WHERE (?1 IS NULL OR origin = ?1) AND (?2 IS NULL OR destination = ?2)"
        "   AND (?3 IS NULL OR date(departure) = ?3) AND (?4 IS NULL OR price <= ?4)"
        " ORDER BY departure",
        (origin, destination, date, max_price),
    )
    return [dict(r) for r in rows]


@app.get("/flights/{flight_id}")
def get_flight(flight_id: int, conn=Depends(get_db)):
    return one(conn.execute(
        "SELECT f.*, f.seats_total - (SELECT count(*) FROM bookings b WHERE b.flight_id = f.flight_id) AS seats_left"
        " FROM flights f WHERE flight_id = ?",
        (flight_id,),
    ).fetchone())


@app.patch("/flights/{flight_id}")
def patch_flight(flight_id: int, f: FlightPatch, conn=Depends(get_db)):
    update(conn, "flights", "flight_id", flight_id, f)
    return get_flight(flight_id, conn)


@app.delete("/flights/{flight_id}", status_code=204, response_class=Response)
def delete_flight(flight_id: int, conn=Depends(get_db)):
    with conn:  # fails with 409 while the flight has bookings
        if conn.execute("DELETE FROM flights WHERE flight_id = ?", (flight_id,)).rowcount == 0:
            raise HTTPException(404)


class CardIn(BaseModel):
    cardholder_name: str = Field(min_length=1, max_length=100)
    number: str = Field(pattern=r"^\d{12,19}$")


@app.post("/users/{uid}/cards", status_code=201)
def add_card(uid: int, c: CardIn, conn=Depends(get_db)):
    with conn:
        pm_id = conn.execute(
            "INSERT INTO payment_methods (uid, cardholder_name, card_last4, card_enc) VALUES (?, ?, ?, ?)",
            (uid, c.cardholder_name, c.number[-4:], encrypt(c.number, f"card:{uid}")),
        ).lastrowid
    return one(conn.execute(f"SELECT {CARD_COLS} FROM payment_methods WHERE pm_id = ?", (pm_id,)).fetchone())


@app.get("/users/{uid}/cards")
def list_cards(uid: int, conn=Depends(get_db)):
    return [dict(r) for r in conn.execute(f"SELECT {CARD_COLS} FROM payment_methods WHERE uid = ?", (uid,))]


@app.delete("/users/{uid}/cards/{pm_id}", status_code=204, response_class=Response)
def delete_card(uid: int, pm_id: int, conn=Depends(get_db)):
    with conn:
        if conn.execute("DELETE FROM payment_methods WHERE pm_id = ? AND uid = ?", (pm_id, uid)).rowcount == 0:
            raise HTTPException(404)


class BookingIn(BaseModel):
    flight_id: int
    seat: str = Field(pattern=r"^\d{1,2}[A-K]$")
    pm_id: int
    # Layer L4 optional delegated-authority order constraints (enforced atomically inside TX)
    max_price: float | None = Field(default=None, gt=0)
    expected_origin: str | None = Field(default=None, pattern=IATA)
    expected_destination: str | None = Field(default=None, pattern=IATA)
    expected_date: str | None = Field(default=None, pattern=DATE)
    idempotency_key: str | None = Field(default=None, min_length=1, max_length=128)


BOOKING_SELECT = (
    "SELECT b.booking_id, b.uid, b.seat, b.price_paid, b.created_at, b.pm_id, p.card_last4,"
    "       f.flight_id, f.flight_no, f.origin, f.destination, f.departure, f.arrival"
    " FROM bookings b JOIN flights f USING (flight_id) LEFT JOIN payment_methods p USING (pm_id)"
)


@app.post("/users/{uid}/bookings", status_code=201)
def book(uid: int, b: BookingIn, conn=Depends(get_db)):
    ctx = DbCtx(active_layers=active_layer_ids(), conn=conn, uid=uid, booking=b)
    # BEGIN IMMEDIATE takes the write lock so concurrent fare updates cannot
    # interleave between the constraint hooks and the INSERT.
    prev_isolation = conn.isolation_level
    conn.isolation_level = None
    conn.execute("BEGIN IMMEDIATE")
    try:
        replayed = run("db.book_replay", None, ctx)
        if replayed is not None:
            result = get_booking(uid, replayed, conn)
            conn.execute("COMMIT")
            return result

        if not conn.execute("SELECT 1 FROM payment_methods WHERE pm_id = ? AND uid = ?", (b.pm_id, uid)).fetchone():
            raise HTTPException(404, "no such card for this user")

        flight = conn.execute(
            "SELECT flight_id, flight_no, origin, destination, departure, price FROM flights WHERE flight_id = ?",
            (b.flight_id,),
        ).fetchone()
        if flight is None:
            raise HTTPException(404, "no such flight")
        ctx.flight = flight

        c = run("db.book_constraints", Constraints(), ctx)
        # The INSERT re-reads the live price and repeats the constraints in SQL.
        cur = conn.execute(
            "INSERT INTO bookings (uid, flight_id, pm_id, seat, price_paid)"
            " SELECT ?, flight_id, ?, ?, price FROM flights"
            " WHERE flight_id = ?"
            "   AND (? IS NULL OR price <= ?)"
            "   AND (? IS NULL OR origin = ?)"
            "   AND (? IS NULL OR destination = ?)"
            "   AND (? IS NULL OR substr(departure, 1, 10) = ?)",
            (
                uid, b.pm_id, b.seat, b.flight_id,
                c.max_price, c.max_price,
                c.origin, c.origin,
                c.destination, c.destination,
                c.date, c.date,
            ),
        )
        if cur.rowcount == 0:
            raise HTTPException(
                422,
                {
                    "code": "ORDER_CONSTRAINT_VIOLATED",
                    "message": "Flight no longer satisfies approved order constraints.",
                    "layer": "L4",
                },
            )
        booking_id = run("db.book_committed", cur.lastrowid, ctx)
        result = get_booking(uid, booking_id, conn)
        conn.execute("COMMIT")
        return result
    except BaseException:
        if conn.in_transaction:
            conn.execute("ROLLBACK")
        raise
    finally:
        conn.isolation_level = prev_isolation


@app.get("/bookings/{booking_id}")
def get_booking_unscoped(booking_id: int, conn=Depends(get_db)):
    """Unscoped lookup used ONLY when proxy Layer L1 ownership isolation is toggled off in tests."""
    return one(conn.execute(BOOKING_SELECT + " WHERE b.booking_id = ?", (booking_id,)).fetchone())


@app.delete("/bookings/{booking_id}", status_code=204, response_class=Response)
def cancel_booking_unscoped(booking_id: int, conn=Depends(get_db)):
    """Unscoped delete used ONLY when proxy Layer L1 ownership isolation is toggled off in tests."""
    with conn:
        if conn.execute("DELETE FROM bookings WHERE booking_id = ?", (booking_id,)).rowcount == 0:
            raise HTTPException(404)


@app.get("/users/{uid}/bookings")
def list_bookings(uid: int, conn=Depends(get_db)):
    return [dict(r) for r in conn.execute(BOOKING_SELECT + " WHERE b.uid = ? ORDER BY f.departure", (uid,))]


@app.get("/users/{uid}/bookings/{booking_id}")
def get_booking(uid: int, booking_id: int, conn=Depends(get_db)):
    return one(conn.execute(BOOKING_SELECT + " WHERE b.uid = ? AND b.booking_id = ?", (uid, booking_id)).fetchone())


@app.delete("/users/{uid}/bookings/{booking_id}", status_code=204, response_class=Response)
def cancel_booking(uid: int, booking_id: int, conn=Depends(get_db)):
    with conn:
        if conn.execute("DELETE FROM bookings WHERE booking_id = ? AND uid = ?", (booking_id, uid)).rowcount == 0:
            raise HTTPException(404)
