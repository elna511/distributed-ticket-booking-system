import uuid

from transactions.db import pool


def sql(query, params=None):
    """Run one SQL statement and return the rows (if any)."""
    conn = pool.getconn()
    try:
        conn.autocommit = True
        with conn.cursor() as cur:
            cur.execute(query, params)
            return cur.fetchall() if cur.description else None
    finally:
        pool.putconn(conn)


def make_customers(n):
    """Create n test customers and return their ids."""
    ids = []
    for i in range(n):
        cid = str(uuid.uuid4())
        sql(
            "INSERT INTO customers (customer_id, full_name, email) "
            "VALUES (%s, %s, %s)",
            (cid, f"Test User {i}", f"test_{uuid.uuid4().hex[:10]}@example.com"),
        )
        ids.append(cid)
    return ids


def free_seat():
    """Return (screening_id, seat_id) of one AVAILABLE seat."""
    rows = sql(
        "SELECT screening_id, seat_id FROM seat_reservations "
        "WHERE status = 'AVAILABLE' LIMIT 1"
    )
    return rows[0]
    

def make_test_screening(n_seats=6):
    """Create a fresh hall + seats + screening + AVAILABLE reservations.
    Returns (screening_id, [seat_ids])."""
    movie_id = sql("SELECT movie_id FROM movies LIMIT 1")[0][0]

    hall_id = str(uuid.uuid4())
    sql(
        "INSERT INTO cinema_halls (hall_id, hall_name, location) "
        "VALUES (%s, %s, %s)",
        (hall_id, f"Test Hall {hall_id[:6]}", "test"),
    )

    seat_ids = []
    for n in range(1, n_seats + 1):
        seat_id = str(uuid.uuid4())
        sql(
            "INSERT INTO seats (seat_id, hall_id, row_label, seat_number) "
            "VALUES (%s, %s, 'T', %s)",
            (seat_id, hall_id, n),
        )
        seat_ids.append(seat_id)

    screening_id = str(uuid.uuid4())
    sql(
        "INSERT INTO screenings "
        "(screening_id, movie_id, hall_id, start_time, end_time, ticket_price) "
        "VALUES (%s, %s, %s, now() + INTERVAL '1 day', "
        "now() + INTERVAL '1 day 2 hours', 50)",
        (screening_id, str(movie_id), hall_id),
    )

    for seat_id in seat_ids:
        sql(
            "INSERT INTO seat_reservations (screening_id, hall_id, seat_id) "
            "VALUES (%s, %s, %s)",
            (screening_id, hall_id, seat_id),
        )
    return screening_id, seat_ids