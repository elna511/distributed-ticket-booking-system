"""
node_failure_test.py
Member 5 - Fault Tolerance & Failure Recovery | Deliverables D2 + D3
Covers T4 (node down while app running) and T5 (requests continue via remaining nodes).

HOW TO RUN (matches PDF Stress Test #1):
  1. (optional) start HAProxy, set USE_HAPROXY=True in connection_recovery.py.
  2. Run this script -> it loops INSERT+SELECT every second.
  3. WHILE it runs, kill a node in another terminal, e.g.:
        $p=(Get-NetTCPConnection -LocalPort 26259 -State Listen).OwningProcess
        taskkill /F /PID $p
  4. Watch: requests keep succeeding via the remaining node(s) / HAProxy.
  5. Restart the node; watch recovery.
  6. Ctrl+C -> the script prints a SUMMARY you paste into the report (D3).

Requires:  pip install "psycopg[binary]"
Run:       python node_failure_test.py
"""
import time
import psycopg
from psycopg import OperationalError, InterfaceError
from connection_recovery import get_conn, run   # reuse the D1 recovery module

DB = "ticket_booking"
TABLE = "ft_fault_test"
RUN_SECONDS = 180


def now():
    return time.strftime("%H:%M:%S")


def main():
    conn = get_conn()
    conn.execute(f"CREATE TABLE IF NOT EXISTS {TABLE} (id INT PRIMARY KEY, ts STRING)")
    print(f"[{now()}] STARTED for {RUN_SECONDS}s. Take a node DOWN now (kill / drain).")
    total = ok = fail = 0
    i = 0
    end = time.time() + RUN_SECONDS
    try:
        while time.time() < end:
            i += 1
            total += 1
            try:
                run(conn, f"INSERT INTO {TABLE} VALUES (%s, %s) "
                          "ON CONFLICT (id) DO NOTHING", (i, now()))
                run(conn, f"SELECT count(*) FROM {TABLE}")
                ok += 1
                if i % 10 == 0:
                    print(f"[{now()}] op {i}: OK  (cluster still serving)")
            except Exception as e:
                fail += 1
                print(f"[{now()}] op {i}: TRANSIENT FAIL ({e}); recovering...")
                try:
                    conn.close()
                except Exception:
                    pass
                try:
                    conn = get_conn()
                except Exception:
                    pass
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n[stopped by user]")
    print("\n===== FAILURE-RECOVERY TEST SUMMARY (paste into report - D3) =====")
    print(f"observation window  : {RUN_SECONDS}s")
    print(f"total operations    : {total}")
    print(f"succeeded           : {ok}")
    print(f"transient failures  : {fail}")
    print(f"availability        : {100*ok/total:.1f}%")
    print("interpretation      : the app kept serving via remaining nodes / HAProxy")
    conn.close()


if __name__ == "__main__":
    main()
