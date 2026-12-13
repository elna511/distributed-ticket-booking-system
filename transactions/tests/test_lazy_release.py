import uuid

from transactions.booking_service import hold_seats
from transactions.tests.helpers import make_customers, make_test_screening, sql


def test_new_customer_can_take_seat_after_hold_expired():
    screening, seats = make_test_screening(2)
    seat_a, seat_b = seats
    cust1, cust2 = make_customers(2)

    first = hold_seats(cust1, screening, [seat_a, seat_b], str(uuid.uuid4()))
    sql("UPDATE seat_reservations SET reserved_until = now() - INTERVAL '1 minute' "
        "WHERE booking_id = %s", (first["booking_id"],))

    # Customer 2 asks for only ONE of those seats; no background worker running
    second = hold_seats(cust2, screening, [seat_a], str(uuid.uuid4()))

    old_status = sql("SELECT status FROM bookings WHERE booking_id = %s",
                     (first["booking_id"],))[0][0]
    other_seat = sql("SELECT status FROM seat_reservations "
                     "WHERE screening_id = %s AND seat_id = %s",
                     (screening, seat_b))[0][0]
    print()
    print("customer 2 booking :", second["status"])
    print("customer 1 booking :", old_status)
    print("customer 1's other seat:", other_seat)

    assert second["status"] == "PENDING"
    assert old_status == "EXPIRED"
    assert other_seat == "AVAILABLE"      # whole old booking released, not half