import threading
import uuid

from transactions.booking_service import hold_seats
from transactions.errors import SeatUnavailable
from transactions.tests.helpers import make_customers, make_test_screening, sql


def test_same_seat_different_screenings():
    # Screening 1 comes with a new hall and 2 seats
    screening1, seats = make_test_screening(2)
    seat = seats[0]

    # Screening 2: SAME hall, SAME seats, different time
    hall_id, movie_id = sql(
        "SELECT hall_id, movie_id FROM screenings WHERE screening_id = %s",
        (screening1,),
    )[0]
    screening2 = str(uuid.uuid4())
    sql(
        "INSERT INTO screenings "
        "(screening_id, movie_id, hall_id, start_time, end_time, ticket_price) "
        "VALUES (%s, %s, %s, now() + INTERVAL '2 days', "
        "now() + INTERVAL '2 days 2 hours', 50)",
        (screening2, str(movie_id), str(hall_id)),
    )
    for s in seats:
        sql(
            "INSERT INTO seat_reservations (screening_id, hall_id, seat_id) "
            "VALUES (%s, %s, %s)",
            (screening2, str(hall_id), s),
        )

    cust_a, cust_b, cust_c = make_customers(3)

    # A (screening 1) and B (screening 2) ask for the same seat at the same time
    barrier = threading.Barrier(2)
    results = {}

    def worker(name, customer, screening):
        barrier.wait()
        try:
            results[name] = hold_seats(customer, screening, [seat], str(uuid.uuid4()))
        except Exception as e:
            results[name] = repr(e)

    ta = threading.Thread(target=worker, args=("A", cust_a, screening1))
    tb = threading.Thread(target=worker, args=("B", cust_b, screening2))
    ta.start(); tb.start(); ta.join(); tb.join()

    print()
    print("A, screening 1:", results["A"])
    print("B, screening 2:", results["B"])

    # Both must succeed, because they are different screenings
    assert isinstance(results["A"], dict) and results["A"]["status"] == "PENDING"
    assert isinstance(results["B"], dict) and results["B"]["status"] == "PENDING"

    # C asks for the seat in screening 1 again: now it must be refused
    try:
        hold_seats(cust_c, screening1, [seat], str(uuid.uuid4()))
        assert False, "C should have been refused"
    except SeatUnavailable:
        print("C, screening 1: SeatUnavailable (correct)")

    held = sql(
        "SELECT count(*) FROM seat_reservations "
        "WHERE seat_id = %s AND status = 'HELD'", (seat,)
    )[0][0]
    assert held == 2        # same seat, held in two screenings