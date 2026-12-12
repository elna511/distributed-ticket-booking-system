import os, time, uuid, random, csv
from concurrent.futures import ThreadPoolExecutor
from psycopg_pool import ConnectionPool
from psycopg import errors

DSN = os.getenv("DATABASE_URL", "postgresql://root@localhost:26257/ticket_booking?sslmode=disable")
POOL = ConnectionPool(DSN, min_size=10, max_size=120, open=True)
MAX_RETRIES = 6
TAG = "loadtest-"

class SeatUnavailable(Exception): pass

def hold_seat(customer_id, screening_id, seat_id, idem_key):
    for attempt in range(MAX_RETRIES):
        try:
            with POOL.connection() as conn:
                with conn.transaction():
                    row = conn.execute(
                        "SELECT booking_id FROM bookings WHERE customer_id=%s AND idempotency_key=%s",
                        (customer_id, idem_key)).fetchone()
                    if row:
                        return row[0], attempt
                    conn.execute("""UPDATE seat_reservations
                        SET status='AVAILABLE', booking_id=NULL, reserved_until=NULL, updated_at=now()
                        WHERE screening_id=%s AND seat_id=%s AND status='HELD' AND reserved_until <= now()""",
                        (screening_id, seat_id))
                    price = conn.execute("SELECT ticket_price FROM screenings WHERE screening_id=%s",
                                         (screening_id,)).fetchone()[0]
                    bid = conn.execute("""INSERT INTO bookings
                        (customer_id, screening_id, status, total_amount, idempotency_key)
                        VALUES (%s,%s,'PENDING',%s,%s) RETURNING booking_id""",
                        (customer_id, screening_id, price, idem_key)).fetchone()[0]
                    cur = conn.execute("""UPDATE seat_reservations
                        SET status='HELD', booking_id=%s,
                            reserved_until=now()+INTERVAL '10 minutes', updated_at=now()
                        WHERE screening_id=%s AND seat_id=%s AND status='AVAILABLE'""",
                        (bid, screening_id, seat_id))
                    if cur.rowcount == 0:
                        raise SeatUnavailable()
                    conn.execute("""INSERT INTO booking_tickets
                        (booking_id, screening_id, seat_id, price) VALUES (%s,%s,%s,%s)""",
                        (bid, screening_id, seat_id, price))
                    return bid, attempt
        except SeatUnavailable:
            raise
        except errors.SerializationFailure:
            time.sleep(min(2 ** attempt * 0.02, 1) * random.uniform(0.5, 1.5))
    raise RuntimeError("retry_exhausted")

def worker(task):
    customer_id, screening_id, seat_id = task
    t0 = time.perf_counter()
    try:
        _, retries = hold_seat(customer_id, screening_id, seat_id, TAG + str(uuid.uuid4()))
        status = "success"
    except SeatUnavailable:
        status, retries = "seat_unavailable", 0
    except RuntimeError:
        status, retries = "retry_exhausted", MAX_RETRIES
    except Exception:
        status, retries = "connection_error", 0
    return status, (time.perf_counter() - t0) * 1000, retries

def run(name, tasks, concurrency):
    t0 = time.perf_counter()
    with ThreadPoolExecutor(concurrency) as ex:
        results = list(ex.map(worker, tasks))
    elapsed = time.perf_counter() - t0
    lat = sorted(r[1] for r in results)
    counts = {}
    for s, _, _ in results:
        counts[s] = counts.get(s, 0) + 1
    p = lambda q: lat[min(int(len(lat) * q), len(lat) - 1)]
    row = dict(scenario=name, concurrency=concurrency, requests=len(tasks),
               seconds=round(elapsed, 2), rps=round(len(tasks) / elapsed, 1),
               p50=round(p(.5), 1), p95=round(p(.95), 1), p99=round(p(.99), 1),
               total_retries=sum(r[2] for r in results), **counts)
    print(row)
    return row

def q(sql, args=()):
    with POOL.connection() as c:
        cur = c.execute(sql, args)
        return cur.fetchall() if cur.description else None

def cleanup(screening_id):
    q("""DELETE FROM booking_tickets WHERE booking_id IN
         (SELECT booking_id FROM bookings WHERE idempotency_key LIKE %s)""", (TAG + "%",))
    q("""UPDATE seat_reservations SET status='AVAILABLE', booking_id=NULL,
         reserved_until=NULL, updated_at=now()
         WHERE booking_id IN (SELECT booking_id FROM bookings WHERE idempotency_key LIKE %s)""",
      (TAG + "%",))
    q("DELETE FROM bookings WHERE idempotency_key LIKE %s", (TAG + "%",))

def verify(screening_id):
    bad = q("""SELECT bt.seat_id, count(*) FROM booking_tickets bt
               JOIN bookings b USING (booking_id)
               WHERE bt.screening_id=%s AND b.status IN ('PENDING','CONFIRMED')
               GROUP BY bt.seat_id HAVING count(*) > 1""", (screening_id,))
    print("seats with >1 active ticket:", len(bad))
    return len(bad)

if __name__ == "__main__":
    os.makedirs("results", exist_ok=True)
    customers = [r[0] for r in q("SELECT customer_id FROM customers")]
    # use the screening that has the most free seats (run load_seed.sql first!)
    screening = q("""SELECT screening_id FROM seat_reservations
                     WHERE status='AVAILABLE'
                       AND screening_id IN (SELECT screening_id FROM screenings WHERE status='SCHEDULED')
                     GROUP BY screening_id ORDER BY count(*) DESC LIMIT 1""")[0][0]
    cleanup(screening)
    seats = [r[0] for r in q("""SELECT seat_id FROM seat_reservations
             WHERE screening_id=%s AND status='AVAILABLE'""", (screening,))]
    print(f"customers={len(customers)} available_seats={len(seats)}")
    if len(seats) < 100 or len(customers) < 50:
        raise SystemExit("Not enough test data. Run:  python run_sql.py load_seed.sql")
    rows = []
    for c in (10, 50, 100):
        cleanup(screening)
        hot = seats[0]
        rows.append(run("same_seat", [(random.choice(customers), screening, hot)] * c, c))
        won = q("""SELECT count(*) FROM bookings WHERE idempotency_key LIKE %s
                   AND status='PENDING'""", (TAG + "%",))[0][0]
        print(f"  winners for the hot seat: {won} (expected 1)")
        verify(screening)
    for c in (10, 50, 100):
        cleanup(screening)
        chosen = random.sample(seats, c)
        rows.append(run("different_seats",
                        [(random.choice(customers), screening, s) for s in chosen], c))
        verify(screening)
    cleanup(screening)
    with open("results/load_results.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=sorted({k for r in rows for k in r}))
        w.writeheader(); w.writerows(rows)
