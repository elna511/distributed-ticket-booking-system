"""Run a .sql file on the database (no cockroach command needed).
Usage:  python run_sql.py load_seed.sql
"""
import os, sys
import psycopg

DSN = os.getenv("DATABASE_URL", "postgresql://root@localhost:26257/ticket_booking?sslmode=disable")

def main(path):
    text = open(path, encoding="utf-8").read()
    lines = [l for l in text.splitlines() if not l.strip().startswith("--")]
    statements = [s.strip() for s in "\n".join(lines).split(";") if s.strip()]
    with psycopg.connect(DSN, autocommit=True) as conn:
        for i, st in enumerate(statements, 1):
            try:
                conn.execute(st)
                print(f"[{i}/{len(statements)}] OK")
            except Exception as e:
                print(f"[{i}/{len(statements)}] ERROR: {e}\n{st[:200]}")
                sys.exit(1)
    print("Done.")

if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: python run_sql.py <file.sql>")
    main(sys.argv[1])
