import csv
import os
import random
import statistics
import sys
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor

from transactions.booking_service import confirm_booking, hold_seats
from transactions.check_consistency import run_checks
from transactions.errors import SeatUnavailable
from transactions.retry import stats
from transactions.tests.helpers import make_customers, make_test_screening

RESULTS_FILE = "transactions/load_results.csv"


def run(threads, requests=300, n_seats=200, n_customers=40):
    screening, seats = make_test_screening(n_seats)
    customers = make_customers(n_customers)
    retries_before = stats["retries"]
    conn_errors_before = stats["conn_errors"]

    lock = threading.Lock()
    outcome = {"held": 0, "confirmed": 0, "unavailable": 0, "error": 0}
    latencies = []
    errors = []

    def one(_):
        customer = random.choice(customers)
        start = random.randrange(n_seats - 1)
        chosen = seats[start:start + random.choice([1, 2])]
        t0 = time.perf_counter()
        try:
            r = hold_seats(customer, screening, chosen, str(uuid.uuid4()))
            took = time.perf_counter() - t0
            with lock:
                outcome["held"] += 1
                latencies.append(took)
            if random.random() < 0.7:
                confirm_booking(customer, r["booking_id"])
                with lock:
                    outcome["confirmed"] += 1
        except SeatUnavailable:
            with lock:
                outcome["unavailable"] += 1
                latencies.append(time.perf_counter() - t0)
        except Exception as e:
            with lock:
                outcome["error"] += 1
                errors.append(repr(e))

    t_start = time.perf_counter()
    with ThreadPoolExecutor(max_workers=threads) as ex:
        list(ex.map(one, range(requests)))
    total = time.perf_counter() - t_start

    latencies.sort()
    avg = statistics.mean(latencies) * 1000
    p95 = latencies[int(0.95 * len(latencies)) - 1] * 1000
    worst = latencies[-1] * 1000
    throughput = requests / total
    retries = stats["retries"] - retries_before
    conn_errors = stats["conn_errors"] - conn_errors_before

    print()
    print(f"=== {threads} threads, {requests} requests, {n_seats} seats ===")
    print(f"total time     : {total:.2f} s")
    print(f"throughput     : {throughput:.1f} requests/s")
    print(f"latency (hold) : avg {avg:.0f} ms | p95 {p95:.0f} ms | max {worst:.0f} ms")
    print(f"outcomes       : {outcome}")
    print(f"retries (40001): {retries}   connection errors: {conn_errors}")
    if errors:
        print("first errors   :", errors[:2])
    failed = run_checks(verbose=False)
    print("consistency    :", "OK" if failed == 0 else f"{failed} CHECK(S) FAILED")

    new_file = not os.path.exists(RESULTS_FILE)
    with open(RESULTS_FILE, "a", newline="") as f:
        w = csv.writer(f)
        if new_file:
            w.writerow(["threads", "requests", "seats", "total_s", "req_per_s",
                        "avg_ms", "p95_ms", "max_ms", "held", "confirmed",
                        "unavailable", "errors", "retries", "consistency_failed"])
        w.writerow([threads, requests, n_seats, f"{total:.2f}", f"{throughput:.1f}",
                    f"{avg:.0f}", f"{p95:.0f}", f"{worst:.0f}", outcome["held"],
                    outcome["confirmed"], outcome["unavailable"], outcome["error"],
                    retries, failed])


if __name__ == "__main__":
    levels = [int(sys.argv[1])] if len(sys.argv) > 1 else [5, 20, 50]
    for n in levels:
        run(n)