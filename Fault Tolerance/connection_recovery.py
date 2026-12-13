"""
connection_recovery.py
Member 5 - Fault Tolerance & Failure Recovery | Deliverable D1
Covers T1 (connection failure handling) and T2 (application reconnection).

Demonstrates:
  * Retry when OPENING a connection (transient failure handling).
  * RECONNECT to a different LIVE node when the current node dies (T2/T5).
  * Idempotent writes (ON CONFLICT DO NOTHING) so retries never duplicate
    committed data (supports T7 consistency).

Requires:  pip install "psycopg[binary]"   (psycopg 3)
Run:       python connection_recovery.py
"""
import time
import psycopg
from psycopg import OperationalError, InterfaceError

# ---------------- CONFIG ----------------
DB = "ticket_booking"
USER = "root"
# If Member 2 set up HAProxy, set USE_HAPROXY=True and fill its address.
USE_HAPROXY = False
HAPROXY_HOST, HAPROXY_PORT = "localhost", 26000
# Node list the app rotates through when a node goes down (no HAProxy).
NODES = [("localhost", 26257), ("localhost", 26258), ("localhost", 26259)]
# ----------------------------------------


def _open(host, port):
    return psycopg.connect(host=host, port=port, dbname=DB, user=USER,
                           autocommit=True, connect_timeout=5)


def get_conn(attempts=9, wait=2):
    """Open a connection, retrying across nodes / HAProxy on failure (T1)."""
    addrs = [(HAPROXY_HOST, HAPROXY_PORT)] if USE_HAPROXY else list(NODES)
    last = None
    for i in range(attempts):
        host, port = addrs[i % len(addrs)]
        try:
            c = _open(host, port)
            print(f"[connect] OK via {host}:{port} (attempt {i+1})")
            return c
        except (OperationalError, InterfaceError) as e:
            last = e
            print(f"[connect] FAIL {host}:{port} -> {e}; retry in {wait}s")
            time.sleep(wait)
    raise last


def run(conn, sql, params=None, retries=3):
    """Execute a statement; on connection loss RECONNECT and retry (T2)."""
    for _ in range(retries):
        try:
            cur = conn.cursor()
            cur.execute(sql, params)
            return cur
        except (OperationalError, InterfaceError) as e:
            print(f"[run] connection lost ({e}); reconnecting to a live node...")
            try:
                conn.close()
            except Exception:
                pass
            conn = get_conn()          # <-- the recovery logic
            continue
    raise RuntimeError("query failed after retries")


def idempotent_insert(conn, key, customer, screening):
    """Safe-to-retry insert: duplicate key is a no-op (T7 consistency)."""
    run(conn,
        "INSERT INTO bookings (customer_id, screening_id, idempotency_key) "
        "VALUES (%s, %s, %s) ON CONFLICT (idempotency_key) DO NOTHING",
        (customer, screening, key))


if __name__ == "__main__":
    conn = get_conn()
    # Idempotent-write demo: running the insert 3x must keep exactly 1 row.
    conn.execute("CREATE TABLE IF NOT EXISTS ft_recovery_test (k STRING PRIMARY KEY, v INT)")
    for _ in range(3):
        run(conn, "INSERT INTO ft_recovery_test VALUES ('x', 1) ON CONFLICT (k) DO NOTHING")
    n = run(conn, "SELECT count(*) FROM ft_recovery_test WHERE k='x'").fetchone()[0]
    print(f"rows for key 'x' = {n}  (expected 1 -> insert is idempotent)")
    conn.close()
