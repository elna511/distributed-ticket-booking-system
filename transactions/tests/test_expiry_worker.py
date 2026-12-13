import time
import uuid

from transactions.booking_service import hold_seats, start_expiry_worker
from transactions.tests.helpers import make_customers, make_test_screening, sql


def test_background_worker_releases_expired_holds():
    screening, seats = make_test_screening(2)
    seat = seats[0]
    customer = make_customers(1)[0]

    b = hold_seats(customer, screening, [seat], str(uuid.uuid4()))

    # Pretend the 10 minutes passed
    sql("UPDATE seat_reservations SET reserved_until = now() - INTERVAL '1 minute' "
        "WHERE booking_id = %s", (b["booking_id"],))

    stop = start_expiry_worker(interval=1)
    status = None
    try:
        for _ in range(10):
            time.sleep(1)
            status = sql(
                "SELECT status FROM seat_reservations "
                "WHERE screening_id = %s AND seat_id = %s", (screening, seat)
            )[0][0]
            if status == "AVAILABLE":
                break
    finally:
        stop.set()

    booking_status = sql(
        "SELECT status FROM bookings WHERE booking_id = %s", (b["booking_id"],)
    )[0][0]
    print()
    print("seat after worker   :", status)
    print("booking after worker:", booking_status)

    assert status == "AVAILABLE"
    assert booking_status == "EXPIRED"