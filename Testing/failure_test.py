"""Node-failure test (Member 6 + Member 5).
Runs a continuous book->release workload and records every operation with a timestamp,
so we can plot throughput / errors / latency before, during and after a node failure.

Usage (manual node stop):
    python failure_test.py --duration 120 --stop-at 40 --start-at 80
    -> when the script prints ">>> STOP THE NODE NOW", stop one node yourself.

Usage (automatic, Docker):
    python failure_test.py --duration 120 --stop-at 40 --start-at 80 --container roach2

Needs load_seed.sql executed first (uses the load-test hall).
"""
import os, time, uuid, csv, random, threading, argparse, subprocess
from concurrent.futures import ThreadPoolExecutor
import psycopg
from psycopg import errors, OperationalError
from psycopg_pool import ConnectionPool, PoolTimeout

DSN = os.getenv("DATABASE_URL", "postgresql://root@localhost:26257/ticket_booking?sslmode=disable")
SCREENING = "a1000000-0000-4000-8000-000000000001"
MAX_ATTEMPTS = 8
RETRYABLE = (OperationalError, PoolTimeout, psycopg.InterfaceError)   # includes serialization failures

POOL = ConnectionPool(DSN, min_size=5, max_size=80, timeout=5,
                      check=ConnectionPool.check_connection, open=True)

class SeatBusy(Exception): pass

def txn(fn, *args):
    """Run fn in a transaction; retry on serialization errors AND connection failures."""
    last = None
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            with POOL.connection() as conn:
                with conn.transaction():
                    return fn(conn, *args), attempt
        except RETRYABLE as e:
            last = e
            time.sleep(min(0.1 * 2 ** (attempt - 1), 2) * random.uniform(0.5, 1.5))
    raise last

def hold(conn, customer, seat, key):
    row = conn.execute("SELECT booking_id FROM bookings WHERE customer_id=%s AND idempotency_key=%s",
                       (customer, key)).fetchone()
    if row:                                   # idempotent: this request already committed
        return row[0]
    price = conn.execute("SELECT ticket_price FROM screenings WHERE screening_id=%s", (SCREENING,)).fetchone()[0]
    bid = conn.execute("""INSERT INTO bookings (customer_id, screening_id, status, total_amount, idempotency_key)
                          VALUES (%s,%s,'PENDING',%s,%s) RETURNING booking_id""",
                       (customer, SCREENING, price, key)).fetchone()[0]
    cur = conn.execute("""UPDATE seat_reservations SET status='HELD', booking_id=%s,
                          reserved_until=now()+INTERVAL '10 minutes', updated_at=now()
                          WHERE screening_id=%s AND seat_id=%s AND status='AVAILABLE'""",
                       (bid, SCREENING, seat))
    if cur.rowcount == 0:
        raise SeatBusy()
    conn.execute("INSERT INTO booking_tickets (booking_id, screening_id, seat_id, price) VALUES (%s,%s,%s,%s)",
                 (bid, SCREENING, seat, price))
    return bid

def release(conn, booking_id, seat):
    conn.execute("DELETE FROM booking_tickets WHERE booking_id=%s", (booking_id,))
    conn.execute("""UPDATE seat_reservations SET status='AVAILABLE', booking_id=NULL, reserved_until=NULL,
                    updated_at=now() WHERE screening_id=%s AND seat_id=%s AND booking_id=%s""",
                 (SCREENING, seat, booking_id))
    conn.execute("UPDATE bookings SET status='CANCELLED' WHERE booking_id=%s", (booking_id,))

def reset(conn):
    conn.execute("DELETE FROM booking_tickets WHERE screening_id=%s", (SCREENING,))
    conn.execute("""UPDATE seat_reservations SET status='AVAILABLE', booking_id=NULL, reserved_until=NULL,
                    updated_at=now() WHERE screening_id=%s""", (SCREENING,))
    conn.execute("DELETE FROM bookings WHERE screening_id=%s", (SCREENING,))

def cleanup_seat(conn, seat):
    """After a failed operation the hold may have been committed without us knowing.
    Free the seat so the next operation is not blocked by our own leftover hold."""
    conn.execute("DELETE FROM booking_tickets WHERE screening_id=%s AND seat_id=%s", (SCREENING, seat))
    rows = conn.execute("""UPDATE seat_reservations SET status='AVAILABLE', booking_id=NULL,
                           reserved_until=NULL, updated_at=now()
                           WHERE screening_id=%s AND seat_id=%s AND status<>'AVAILABLE'
                           RETURNING booking_id""", (SCREENING, seat)).fetchall()
    for (b,) in rows:
        conn.execute("UPDATE bookings SET status='CANCELLED' WHERE booking_id=%s", (b,))

def worker(idx, seat, start, end, events):
    customer = f"f0000000-0000-4000-8000-{idx + 1:012d}"
    dirty = False
    while time.time() < end:
        if dirty:                                   # clean our own leftovers first
            try:
                txn(cleanup_seat, seat)
                dirty = False
            except Exception:
                time.sleep(0.5)
                continue
        t0 = time.time()
        key = f"failtest-{uuid.uuid4()}"
        try:
            bid, a1 = txn(hold, customer, seat, key)
            _, a2 = txn(release, bid, seat)
            events.append((round(t0 - start, 3), round((time.time() - t0) * 1000, 1), "success", "", a1 + a2 - 2))
        except Exception as e:
            events.append((round(t0 - start, 3), round((time.time() - t0) * 1000, 1), "error", type(e).__name__, MAX_ATTEMPTS))
            dirty = True
            time.sleep(0.2)

def docker(action, container):
    r = subprocess.run(["docker", action, container], capture_output=True, text=True)
    print(f"    docker {action} {container}: {(r.stdout or r.stderr).strip()}")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--duration", type=int, default=120)
    ap.add_argument("--threads", type=int, default=30)
    ap.add_argument("--stop-at", type=int, default=40)
    ap.add_argument("--start-at", type=int, default=80)
    ap.add_argument("--container", default=None, help="docker container name to stop/start automatically")
    ap.add_argument("--kill", action="store_true", help="use docker kill (abrupt crash) instead of docker stop (graceful)")
    ap.add_argument("--tag", default="", help="suffix for result files, e.g. --tag kill -> failure_events_kill.csv")
    a = ap.parse_args()

    os.makedirs("results", exist_ok=True)
    suffix = f"_{a.tag}" if a.tag else ""
    with POOL.connection() as c:
        reset(c)
        seats = [r[0] for r in c.execute("""SELECT seat_id FROM seat_reservations WHERE screening_id=%s
                                           ORDER BY seat_id LIMIT %s""", (SCREENING, a.threads)).fetchall()]
    if len(seats) < a.threads:
        raise SystemExit("Not enough seats. Run: python run_sql.py load_seed.sql")

    events, markers = [], []
    start = time.time()
    end = start + a.duration

    def timeline():
        down = "node_killed" if a.kill else "node_stopped"
        for when, name in ((a.stop_at, down), (a.start_at, "node_restarted")):
            time.sleep(max(0, start + when - time.time()))
            markers.append((round(time.time() - start, 1), name))
            if a.container:
                docker(("kill" if a.kill else "stop") if name == down else "start", a.container)
            else:
                print(f">>> {'STOP THE NODE' if name == down else 'START THE NODE'} NOW (t={when}s)")
    threading.Thread(target=timeline, daemon=True).start()

    print(f"Running {a.duration}s with {a.threads} workers...")
    with ThreadPoolExecutor(a.threads) as ex:
        for i in range(a.threads):
            ex.submit(worker, i, seats[i], start, end, events)

    with open(f"results/failure_events{suffix}.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["t", "latency_ms", "status", "error", "retries"]); w.writerows(sorted(events))
    with open(f"results/failure_markers{suffix}.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["t", "event"]); w.writerows(markers)

    print("\nsecond-bucket summary (10s):")
    for b in range(0, a.duration, 10):
        ev = [e for e in events if b <= e[0] < b + 10]
        ok = sum(1 for e in ev if e[2] == "success")
        print(f"  {b:>3}-{b+10:<3}s  ok={ok:<5} errors={len(ev)-ok}")
    # data checks after the test
    ok_count = sum(1 for e in events if e[2] == "success")
    with POOL.connection() as c:
        stuck = c.execute("""SELECT count(*) FROM seat_reservations
                             WHERE screening_id=%s AND status<>'AVAILABLE'""", (SCREENING,)).fetchone()[0]
        dup = c.execute("""SELECT count(*) FROM (SELECT seat_id FROM booking_tickets WHERE screening_id=%s
                           GROUP BY seat_id HAVING count(*)>1)""", (SCREENING,)).fetchone()[0]
        saved = c.execute("""SELECT count(*) FROM bookings WHERE screening_id=%s
                             AND idempotency_key LIKE %s""", (SCREENING, "failtest-%")).fetchone()[0]
    print(f"\nconsistency: seats left non-AVAILABLE={stuck} (expect 0), seats with duplicate tickets={dup} (expect 0)")
    verdict = "PASS" if saved >= ok_count else "FAIL - committed data missing!"
    print(f"no-data-loss: acknowledged successes={ok_count}, bookings found in DB={saved} (DB must be >= successes) -> {verdict}")
    POOL.close()

if __name__ == "__main__":
    main()
