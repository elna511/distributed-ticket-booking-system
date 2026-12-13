from transactions.tests.helpers import sql

CHECKS = {
    "1. Duplicate reservation rows for the same screening+seat": """
        SELECT screening_id, seat_id, count(*)
        FROM seat_reservations
        GROUP BY screening_id, seat_id HAVING count(*) > 1
    """,
    "2. BOOKED seat whose booking is not CONFIRMED": """
        SELECT r.reservation_id
        FROM seat_reservations r JOIN bookings b ON b.booking_id = r.booking_id
        WHERE r.status = 'BOOKED' AND b.status <> 'CONFIRMED'
    """,
    "3. HELD seat whose booking is not PENDING": """
        SELECT r.reservation_id
        FROM seat_reservations r JOIN bookings b ON b.booking_id = r.booking_id
        WHERE r.status = 'HELD' AND b.status <> 'PENDING'
    """,
    "4. Ticket without a BOOKED seat of the same booking": """
        SELECT t.ticket_id
        FROM booking_tickets t
        LEFT JOIN seat_reservations r
          ON r.booking_id = t.booking_id
         AND r.screening_id = t.screening_id
         AND r.seat_id = t.seat_id
         AND r.status = 'BOOKED'
        WHERE r.reservation_id IS NULL
    """,
    "5. Same seat has more than one ticket in a screening": """
        SELECT screening_id, seat_id, count(*)
        FROM booking_tickets
        GROUP BY screening_id, seat_id HAVING count(*) > 1
    """,
    "6. CONFIRMED booking: ticket count differs from BOOKED seat count": """
        SELECT b.booking_id
        FROM bookings b
        LEFT JOIN (SELECT booking_id, count(*) n FROM booking_tickets
                   GROUP BY booking_id) t ON t.booking_id = b.booking_id
        LEFT JOIN (SELECT booking_id, count(*) n FROM seat_reservations
                   WHERE status = 'BOOKED' GROUP BY booking_id) r
               ON r.booking_id = b.booking_id
        WHERE b.status = 'CONFIRMED'
          AND coalesce(t.n, 0) <> coalesce(r.n, 0)
    """,
    "7. Ticket belonging to a booking that is not CONFIRMED": """
        SELECT t.ticket_id
        FROM booking_tickets t JOIN bookings b ON b.booking_id = t.booking_id
        WHERE b.status <> 'CONFIRMED'
    """,
}


def run_checks(verbose=True):
    """Return the number of failed checks (0 = database is consistent)."""
    failed = 0
    for name, query in CHECKS.items():
        rows = sql(query)
        if rows:
            failed += 1
            if verbose:
                print(f"FAIL  {name}  ->  {len(rows)} row(s), e.g. {rows[0]}")
        elif verbose:
            print(f"OK    {name}")
    return failed


if __name__ == "__main__":
    bad = run_checks()
    print()
    print("DATABASE IS CONSISTENT" if bad == 0 else f"{bad} CHECK(S) FAILED")