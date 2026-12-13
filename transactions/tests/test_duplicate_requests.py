import threading
import uuid

from transactions.booking_service import hold_seats
from transactions.tests.helpers import make_customers, make_test_screening, sql

N = 20  # the same request sent 20 times at once


def test_duplicate_requests_in_parallel():
    screening, seats = make_test_screening(3)
    seat = seats[0]
    customer = make_customers(1)[0]
    key = "dup-" + uuid.uuid4().hex

    barrier = threading.Barrier(N)
    results = []

    def worker():
        barrier.wait()
        try:
            results.append(hold_seats(customer, screening, [seat], key))
        except Exception as e:
            results.append({"error": repr(e)})

    threads = [threading.Thread(target=worker) for _ in range(N)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    errors = [r for r in results if "error" in r]
    good = [r for r in results if "error" not in r]
    booking_ids = {r["booking_id"] for r in good}
    newly_created = [r for r in good if not r["replayed"]]

    bookings_in_db = sql(
        "SELECT count(*) FROM bookings "
        "WHERE customer_id = %s AND idempotency_key = %s",
        (customer, key),
    )[0][0]

    print()
    print(f"same request sent       : {N} times")
    print(f"errors                  : {len(errors)}  {errors[:2]}")
    print(f"different booking ids   : {len(booking_ids)}")
    print(f"created a new booking   : {len(newly_created)}")
    print(f"replayed old result     : {len(good) - len(newly_created)}")
    print(f"booking rows in database: {bookings_in_db}")

    assert len(errors) == 0
    assert len(booking_ids) == 1
    assert len(newly_created) == 1
    assert bookings_in_db == 1