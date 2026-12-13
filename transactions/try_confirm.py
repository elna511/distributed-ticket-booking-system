import uuid

from transactions.booking_service import (
    cancel_booking, confirm_booking, hold_seats,
)
from transactions.db import pool
from transactions.errors import HoldExpired


def sql(query, params=None):
    conn = pool.getconn()
    try:
        conn.autocommit = True
        with conn.cursor() as cur:
            cur.execute(query, params)
            return cur.fetchall() if cur.description else None
    finally:
        pool.putconn(conn)


customer = sql("SELECT customer_id FROM customers LIMIT 1")[0][0]
seats = sql(
    "SELECT screening_id, seat_id FROM seat_reservations "
    "WHERE status = 'AVAILABLE' LIMIT 3"
)
(scr1, seat1), (scr2, seat2), (scr3, seat3) = seats


def key():
    return str(uuid.uuid4())


print("=== Test A: normal booking (Scenario 1) ===")
a = hold_seats(customer, scr1, [seat1], key())
print("hold    :", a)
print("confirm :", confirm_booking(customer, a["booking_id"]))
print("again   :", confirm_booking(customer, a["booking_id"]))
print("seat    :", sql("SELECT status, reserved_until FROM seat_reservations "
                       "WHERE seat_id = %s AND screening_id = %s", (seat1, scr1)))
print("tickets :", sql("SELECT count(*) FROM booking_tickets "
                       "WHERE booking_id = %s", (a["booking_id"],)))

print()
print("=== Test B: hold expires (Scenario 2) ===")
b = hold_seats(customer, scr2, [seat2], key())
print("hold    :", b)
# Pretend 11 minutes passed
sql("UPDATE seat_reservations SET reserved_until = now() - INTERVAL '1 minute' "
    "WHERE booking_id = %s", (b["booking_id"],))
try:
    confirm_booking(customer, b["booking_id"])
    print("confirm : ERROR - should have failed!")
except HoldExpired:
    print("confirm : HoldExpired raised (correct)")
print("booking :", sql("SELECT status FROM bookings WHERE booking_id = %s",
                       (b["booking_id"],)))
print("seat    :", sql("SELECT status, booking_id FROM seat_reservations "
                       "WHERE seat_id = %s AND screening_id = %s", (seat2, scr2)))

print()
print("=== Test C: cancel ===")
c = hold_seats(customer, scr3, [seat3], key())
print("hold    :", c)
print("cancel  :", cancel_booking(customer, c["booking_id"]))
print("seat    :", sql("SELECT status FROM seat_reservations "
                       "WHERE seat_id = %s AND screening_id = %s", (seat3, scr3)))