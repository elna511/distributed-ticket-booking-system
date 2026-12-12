from transactions.db import pool
from transactions.booking_service import hold_seats

# Pick a real customer and a seat that is AVAILABLE
conn = pool.getconn()
cur = conn.cursor()
cur.execute("SELECT customer_id FROM customers LIMIT 1")
customer = cur.fetchone()[0]
cur.execute(
    "SELECT screening_id, seat_id FROM seat_reservations "
    "WHERE status = 'AVAILABLE' LIMIT 1"
)
screening, seat = cur.fetchone()
conn.rollback()
pool.putconn(conn)

print("First call :", hold_seats(customer, screening, [seat], "my-test-key-1"))
print("Same key   :", hold_seats(customer, screening, [seat], "my-test-key-1"))