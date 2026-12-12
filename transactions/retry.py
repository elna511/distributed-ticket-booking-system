import random
import threading
import time

import psycopg2
from psycopg2 import errors

from .db import pool

MAX_RETRIES = 10

# Counters we will use later in the report and load tests
stats = {"retries": 0, "conn_errors": 0}
_lock = threading.Lock()


def run_transaction(fn, *args, **kwargs):
    """
    Run fn(cursor, *args, **kwargs) inside ONE database transaction.
    If CockroachDB says "conflict, please retry" (error 40001),
    wait a little and run the whole function again.
    """
    last_error = None

    for attempt in range(MAX_RETRIES):
        conn = pool.getconn()
        try:
            conn.autocommit = False
            with conn.cursor() as cur:
                result = fn(cur, *args, **kwargs)
            conn.commit()
            return result

        except errors.SerializationFailure as e:
            # CockroachDB aborted us because of a conflict -> retry
            conn.rollback()
            last_error = e
            with _lock:
                stats["retries"] += 1
            wait = min(0.05 * 2 ** attempt, 2.0) * random.uniform(0.5, 1.5)
            time.sleep(wait)

        except (psycopg2.OperationalError, psycopg2.InterfaceError) as e:
            # Connection problem (for example a node went down) -> retry
            last_error = e
            with _lock:
                stats["conn_errors"] += 1
            try:
                conn.rollback()
            except Exception:
                pass
            time.sleep(0.3 * (attempt + 1))

        except Exception:
            # Any other error (like SeatUnavailable): undo and report it
            conn.rollback()
            raise

        finally:
            pool.putconn(conn)

    raise RuntimeError(
        f"Transaction failed after {MAX_RETRIES} attempts: {last_error}"
    )