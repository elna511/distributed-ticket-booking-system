import threading
import uuid

from transactions.booking_service import cancel_booking, hold_seats
from transactions.errors import SeatUnavailable
from transactions.retry import stats
from transactions.tests.helpers import free_seat, make_customers, sql

N = 30  # number of customers fighting for the same seat


def test_same_seat_many_customers():
    screening, seat = free_seat()
    customers = make_customers(N)
    retries_before = stats["retries"]

    barrier = threading.Barrier(N)   # everyone waits, then all start together
    results = []

    def worker(customer):
        barrier.wait()
        try:
            r = hold_seats(customer, screening, [seat], str(uuid.uuid4()))
            results.append(("ok", customer, r["booking_id"]))
        except SeatUnavailable:
            results.append(("unavailable",))
        except Exception as e:
            results.append(("error", repr(e)))

    threads = [threading.Thread(target=worker, args=(c,)) for c in customers]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    ok = [r for r in results if r[0] == "ok"]
    unavailable = [r for r in results if r[0] == "unavailable"]
    errors = [r for r in results if r[0] == "error"]

    print()
    print(f"customers competing  : {N}")
    print(f"successful holds     : {len(ok)}")
    print(f"seat unavailable     : {len(unavailable)}")
    print(f"unexpected errors    : {len(errors)}  {errors[:2]}")
    print(f"serialization retries: {stats['retries'] - retries_before}")

    try:
        # Exactly one winner, everyone else told "unavailable"
        assert len(errors) == 0
        assert len(ok) == 1
        assert len(unavailable) == N - 1

        # The database agrees: one HELD reservation, belonging to the winner
        rows = sql(
            "SELECT status, booking_id FROM seat_reservations "
            "WHERE screening_id = %s AND seat_id = %s",
            (screening, seat),
        )
        assert len(rows) == 1
        assert rows[0][0] == "HELD"
        assert str(rows[0][1]) == ok[0][2]

        # No duplicate bookings were left behind by the losers
        count = sql(
            "SELECT count(*) FROM bookings WHERE customer_id = ANY(%s::UUID[])",
            (customers,),
        )[0][0]
        assert count == 1
    finally:
        # Clean up so the test can be run again
        if ok:
            cancel_booking(ok[0][1], ok[0][2])
            