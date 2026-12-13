"""Load test that exercises Member 4's REAL transaction module (transactions/booking_service.py).

Run from the REPO ROOT after PR #2 is merged (or from the student4-transactions branch):
    pip install psycopg2-binary
    set DATABASE_URL=postgresql://root@localhost:26257/ticket_booking?sslmode=disable   (HAProxy address)
    python Testing/load_test_real.py

NOTE: Member 4's pool allows max 60 connections and raises an error when exhausted,
so concurrency is capped at 50 here (mention this limit as a bottleneck in the report).
"""
import os, sys, csv, time, uuid, random, threading
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from transactions.booking_service import hold_seats, confirm_booking
from transactions.errors import SeatUnavailable
from transactions.retry import stats
from transactions.check_consistency import run_checks
from transactions.tests.helpers import make_customers, make_test_screening, sql

OUT = os.path.join(os.path.dirname(__file__), "results", "load_results_real.csv")


def run(name, tasks, concurrency, sync_start=True, confirm_ratio=0.0):
    """tasks = list of (customer_id, screening_id, [seat_ids])"""
    barrier = threading.Barrier(len(tasks)) if sync_start and len(tasks) == concurrency else None
    r_before, c_before = stats["retries"], stats["conn_errors"]
    err_names = []

    def worker(task):
        customer, screening, seats = task
        if barrier:
            barrier.wait()
        t0 = time.perf_counter()
        try:
            b = hold_seats(customer, screening, seats, str(uuid.uuid4()))
            if confirm_ratio and random.random() < confirm_ratio:
                confirm_booking(customer, b["booking_id"])
            status = "success"
        except SeatUnavailable:
            status = "seat_unavailable"
        except Exception as e:
            status = "error"
            err_names.append(type(e).__name__)
        return status, (time.perf_counter() - t0) * 1000

    t0 = time.perf_counter()
    with ThreadPoolExecutor(concurrency) as ex:
        res = list(ex.map(worker, tasks))
    elapsed = time.perf_counter() - t0

    lat = sorted(r[1] for r in res)
    pct = lambda p: lat[min(int(len(lat) * p), len(lat) - 1)]
    counts = {"success": 0, "seat_unavailable": 0, "error": 0}
    for s, _ in res:
        counts[s] += 1
    row = dict(scenario=name, concurrency=concurrency, requests=len(tasks), seconds=round(elapsed, 2),
               rps=round(len(tasks) / elapsed, 1), p50=round(pct(.5), 1), p95=round(pct(.95), 1),
               p99=round(pct(.99), 1), retries=stats["retries"] - r_before,
               conn_errors=stats["conn_errors"] - c_before,
               consistency_failed=run_checks(verbose=False), **counts)
    print(row)
    if err_names:
        print("   error types:", set(err_names))
    return row


if __name__ == "__main__":
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    rows = []
    levels = (10, 30, 50)

    # 1) CONTENTION: c customers, ONE seat -> exactly one must win
    for c in levels:
        screening, seats = make_test_screening(5)
        customers = make_customers(c)
        row = run("same_seat", [(cu, screening, [seats[0]]) for cu in customers], c)
        held = sql("SELECT count(*) FROM seat_reservations WHERE screening_id=%s AND status='HELD'",
                   (screening,))[0][0]
        print(f"   winners={row['success']} (expected 1), HELD rows in DB={held} (expected 1)")
        rows.append(row)

    # 2) SPREAD: c customers, c different seats -> all should succeed
    for c in levels:
        screening, seats = make_test_screening(200)
        customers = make_customers(c)
        rows.append(run("different_seats",
                        [(cu, screening, [seats[i]]) for i, cu in enumerate(customers)], c))

    # 3) MIXED: 300 requests, 1-2 overlapping seats, 70% confirm afterwards
    for c in levels:
        screening, seats = make_test_screening(200)
        customers = make_customers(40)
        tasks = []
        for _ in range(300):
            s = random.randrange(199)
            tasks.append((random.choice(customers), screening, seats[s:s + random.choice([1, 2])]))
        rows.append(run("mixed", tasks, c, sync_start=False, confirm_ratio=0.7))

    with open(OUT, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
    print("saved", OUT)
