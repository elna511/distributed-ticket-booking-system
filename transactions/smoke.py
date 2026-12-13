from transactions.db import pool

conn = pool.getconn()
cur = conn.cursor()
cur.execute("SELECT version()")
print(cur.fetchone())
cur.execute("SELECT count(*) FROM seat_reservations")
print("seat_reservations rows:", cur.fetchone()[0])
pool.putconn(conn)