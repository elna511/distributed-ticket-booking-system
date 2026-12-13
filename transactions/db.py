import os
from psycopg2.pool import ThreadedConnectionPool

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://root@127.0.0.1:26257/ticket_booking?sslmode=disable",
)

pool = ThreadedConnectionPool(minconn=2, maxconn=60, dsn=DATABASE_URL)