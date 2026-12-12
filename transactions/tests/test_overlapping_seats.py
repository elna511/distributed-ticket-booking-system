import threading
import uuid

from transactions.booking_service import hold_seats
from transactions.errors import SeatUnavailable
from transactions.retry import stats
from transactions.tests.helpers import make_customers, make_test_screening, sql

N = 20


def test_overlapping_seat_pairs():
    screening, seats = make_test_screening(6)
    pairs = [[seats[i], seats[i + 1]] for i in range(5)]   # 5 overlapping pairs
    customers = make_customers(N)
    retries_before = stats["retries"]

    barrier = threading.Barrier(N)
    results = []

    def worker(i):
        barrier.wait()
        try:
            hold_seats(customers[i], screening, pairs[i % 5], str(uuid.uuid4()))
            results.append("ok")
        except SeatUnavailable:
            results.append("unavailable")
        except Exception as e:
            results.append("error: " + repr(e))

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(N)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    ok = results.count("ok")
    unavailable = results.count("unavailable")
    errors = [r for r in results if r.startswith("error")]

    held_seats = sql(
        "SELECT count(*) FROM seat_reservations "
        "WHERE screening_id = %s AND status = 'HELD'", (screening,)
    )[0][0]
    seats_per_booking = sql(
        "SELECT booking_id, count(*) FROM seat_reservations "
        "WHERE screening_id = %s AND booking_id IS NOT NULL "
        "GROUP BY booking_id", (screening,)
    )
    bookings_in_db = sql(
        "SELECT count(*) FROM bookings WHERE screening_id = %s", (screening,)
    )[0][0]

    print()
    print(f"customers competing   : {N}")
    print(f"successful bookings   : {ok}")
    print(f"seat unavailable      : {unavailable}")
    print(f"unexpected errors     : {len(errors)}  {errors[:2]}")
    print(f"serialization retries : {stats['retries'] - retries_before}")
    print(f"seats HELD in database: {held_seats}")
    print(f"bookings in database  : {bookings_in_db}")

    assert len(errors) == 0
    assert 1 <= ok <= 3                              # 6 seats -> at most 3 pairs
    assert held_seats == 2 * ok                      # nobody got half a booking
    assert all(count == 2 for _, count in seats_per_booking)
    assert bookings_in_db == ok                      # losers left nothing behind