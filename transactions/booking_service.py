import uuid
import threading
from psycopg2 import errors as pg_errors

from .errors import (
    BookingNotFound,
    HoldExpired,
    IdempotencyConflict,
    SeatUnavailable,
)
from .retry import run_transaction

HOLD_MINUTES = 10


# ------------------------------------------------------------------
# Helper: release holds whose 10 minutes ran out
# ------------------------------------------------------------------
def _expire_holds(cur, screening_id=None):
    """
    Find PENDING bookings whose held seats have expired,
    mark them EXPIRED and make their seats AVAILABLE again.
    Returns how many bookings were expired.
    """
    sql = """
        UPDATE bookings
        SET status = 'EXPIRED'
        WHERE status = 'PENDING'
          AND booking_id IN (
              SELECT booking_id FROM seat_reservations
              WHERE status = 'HELD' AND reserved_until <= now()
    """
    params = []
    if screening_id is not None:
        sql += " AND screening_id = %s"
        params.append(str(screening_id))
    sql += ") RETURNING booking_id"

    cur.execute(sql, params)
    expired_ids = [str(r[0]) for r in cur.fetchall()]

    if expired_ids:
        cur.execute(
            """
            UPDATE seat_reservations
            SET status = 'AVAILABLE',
                booking_id = NULL,
                reserved_until = NULL,
                updated_at = now()
            WHERE booking_id = ANY(%s::UUID[])
              AND status = 'HELD'
            """,
            (expired_ids,),
        )
    return len(expired_ids)


# ------------------------------------------------------------------
# Hold seats (runs inside ONE transaction)
# ------------------------------------------------------------------
def _hold_seats(cur, customer_id, screening_id, seat_ids, idempotency_key):
    customer_id = str(customer_id)
    screening_id = str(screening_id)
    seat_ids = sorted({str(s) for s in seat_ids})      # remove duplicates

    if not seat_ids:
        raise BookingNotFound("no seats selected")

    # 1. Idempotency: did this customer already send this exact request?
    cur.execute(
        """
        SELECT booking_id, status, screening_id
        FROM bookings
        WHERE customer_id = %s AND idempotency_key = %s
        """,
        (customer_id, idempotency_key),
    )
    existing = cur.fetchone()
    if existing:
        if str(existing[2]) != screening_id:
            raise IdempotencyConflict(
                "this idempotency key was used for a different screening"
            )
        return {
            "booking_id": str(existing[0]),
            "status": existing[1],
            "replayed": True,
        }

    # 2. Free expired holds on the seats we are about to take
    _release_expired_for_seats(cur, screening_id, seat_ids)

    # 3. The screening must exist and be SCHEDULED; get its price
    cur.execute(
        """
        SELECT ticket_price FROM screenings
        WHERE screening_id = %s AND status = 'SCHEDULED'
        """,
        (screening_id,),
    )
    row = cur.fetchone()
    if row is None:
        raise BookingNotFound("screening not found or not scheduled")
    total_amount = row[0] * len(seat_ids)

    # 4. Create the PENDING booking (HELD seats need a booking_id)
    booking_id = str(uuid.uuid4())
    cur.execute(
        """
        INSERT INTO bookings
            (booking_id, customer_id, screening_id, status,
             total_amount, idempotency_key)
        VALUES (%s, %s, %s, 'PENDING', %s, %s)
        """,
        (booking_id, customer_id, screening_id, total_amount, idempotency_key),
    )

    # 5. THE KEY STEP: conditional update.
    #    Only seats that are still AVAILABLE can be taken.
    cur.execute(
        f"""
        UPDATE seat_reservations
        SET status = 'HELD',
            booking_id = %s,
            reserved_until = now() + INTERVAL '{HOLD_MINUTES} minutes',
            updated_at = now()
        WHERE screening_id = %s
          AND seat_id = ANY(%s::UUID[])
          AND status = 'AVAILABLE'
        RETURNING seat_id
        """,
        (booking_id, screening_id, seat_ids),
    )
    held = cur.fetchall()

    # 6. If we did not get ALL seats, cancel everything (rollback)
    if len(held) != len(seat_ids):
        raise SeatUnavailable("one or more seats are not available")

    return {"booking_id": booking_id, "status": "PENDING", "replayed": False}


# ------------------------------------------------------------------
# Public functions (the backend will call these)
# ------------------------------------------------------------------
def _release_expired_for_seats(cur, screening_id, seat_ids):
    """Release expired holds, but ONLY for the seats being requested.
    (Narrow lookup = far fewer conflicts than scanning the whole screening.)"""
    cur.execute(
        """
        SELECT DISTINCT booking_id FROM seat_reservations
        WHERE screening_id = %s
          AND seat_id = ANY(%s::UUID[])
          AND status = 'HELD'
          AND reserved_until <= now()
        """,
        (screening_id, seat_ids),
    )
    ids = [str(r[0]) for r in cur.fetchall()]
    if not ids:
        return 0

    cur.execute(
        "UPDATE bookings SET status = 'EXPIRED' "
        "WHERE booking_id = ANY(%s::UUID[]) AND status = 'PENDING'",
        (ids,),
    )
    cur.execute(
        """
        UPDATE seat_reservations
        SET status = 'AVAILABLE', booking_id = NULL,
            reserved_until = NULL, updated_at = now()
        WHERE booking_id = ANY(%s::UUID[]) AND status = 'HELD'
        """,
        (ids,),
    )
    return len(ids)
def hold_seats(customer_id, screening_id, seat_ids, idempotency_key):
    try:
        return run_transaction(
            _hold_seats, customer_id, screening_id, seat_ids, idempotency_key
        )
    except pg_errors.UniqueViolation:
        # An identical request with the same key won the race.
        # Run again: the lookup will now find its booking and return it.
        return run_transaction(
            _hold_seats, customer_id, screening_id, seat_ids, idempotency_key
        )


def expire_holds(screening_id=None):
    return run_transaction(_expire_holds, screening_id)


# ------------------------------------------------------------------
# Confirm a booking (runs inside ONE transaction)
# ------------------------------------------------------------------
def _confirm_booking(cur, customer_id, booking_id):
    customer_id = str(customer_id)
    booking_id = str(booking_id)

    cur.execute(
        """
        SELECT status, screening_id FROM bookings
        WHERE booking_id = %s AND customer_id = %s
        """,
        (booking_id, customer_id),
    )
    row = cur.fetchone()
    if row is None:
        raise BookingNotFound("booking not found")
    status = row[0]

    # Confirming twice is harmless: just return the same result
    if status == "CONFIRMED":
        return {"booking_id": booking_id, "status": "CONFIRMED", "replayed": True}
    if status == "EXPIRED":
        raise HoldExpired("the 10-minute hold has expired")
    if status != "PENDING":
        raise BookingNotFound("booking cannot be confirmed")

    # How many seats belong to this booking?
    cur.execute(
        "SELECT count(*) FROM seat_reservations WHERE booking_id = %s",
        (booking_id,),
    )
    total_seats = cur.fetchone()[0]

    # Turn HELD into BOOKED, but only if the hold has NOT expired
    cur.execute(
        """
        UPDATE seat_reservations
        SET status = 'BOOKED',
            reserved_until = NULL,
            updated_at = now()
        WHERE booking_id = %s
          AND status = 'HELD'
          AND reserved_until > now()
        RETURNING seat_id
        """,
        (booking_id,),
    )
    booked = cur.fetchall()

    if total_seats == 0 or len(booked) != total_seats:
        raise HoldExpired("the 10-minute hold has expired")

    cur.execute(
        "UPDATE bookings SET status = 'CONFIRMED' "
        "WHERE booking_id = %s AND status = 'PENDING'",
        (booking_id,),
    )

    # One ticket per seat, priced from the screening
    cur.execute(
        """
        INSERT INTO booking_tickets (booking_id, screening_id, seat_id, price)
        SELECT r.booking_id, r.screening_id, r.seat_id, s.ticket_price
        FROM seat_reservations r
        JOIN screenings s ON s.screening_id = r.screening_id
        WHERE r.booking_id = %s AND r.status = 'BOOKED'
        """,
        (booking_id,),
    )

    return {"booking_id": booking_id, "status": "CONFIRMED", "replayed": False}


# ------------------------------------------------------------------
# Cancel a PENDING booking (runs inside ONE transaction)
# ------------------------------------------------------------------
def _cancel_booking(cur, customer_id, booking_id):
    cur.execute(
        """
        UPDATE bookings SET status = 'CANCELLED'
        WHERE booking_id = %s AND customer_id = %s AND status = 'PENDING'
        RETURNING booking_id
        """,
        (str(booking_id), str(customer_id)),
    )
    if cur.fetchone() is None:
        raise BookingNotFound("no pending booking to cancel")

    cur.execute(
        """
        UPDATE seat_reservations
        SET status = 'AVAILABLE',
            booking_id = NULL,
            reserved_until = NULL,
            updated_at = now()
        WHERE booking_id = %s AND status = 'HELD'
        """,
        (str(booking_id),),
    )
    return {"booking_id": str(booking_id), "status": "CANCELLED"}


# ------------------------------------------------------------------
# Public functions
# ------------------------------------------------------------------
def confirm_booking(customer_id, booking_id):
    try:
        return run_transaction(_confirm_booking, customer_id, booking_id)
    except HoldExpired:
        # The failed transaction was rolled back, so save the expiry
        # in a separate transaction, then tell the caller.
        run_transaction(_expire_holds, None)
        raise


def cancel_booking(customer_id, booking_id):
    return run_transaction(_cancel_booking, customer_id, booking_id)


def start_expiry_worker(interval=30):
    """Release expired holds every `interval` seconds in a background thread.
    Returns an Event; call .set() on it to stop the worker."""
    stop = threading.Event()

    def loop():
        while not stop.is_set():
            try:
                expire_holds()
            except Exception as e:
                print("expiry worker error:", e)
            stop.wait(interval)

    threading.Thread(target=loop, daemon=True).start()
    return stop