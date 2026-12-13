# Load Testing (Member 6)

## 1) Install
pip install -r requirements.txt

## 2) Connection (through HAProxy)
Windows:   set DATABASE_URL=postgresql://root@localhost:26257/ticket_booking?sslmode=disable
Mac/Linux: export DATABASE_URL=postgresql://root@localhost:26257/ticket_booking?sslmode=disable

## 3) Prepare data (once). Needs schema.sql, indexes.sql, seed.sql already executed.
python run_sql.py load_seed.sql

## 4) Direct DB test (contention + spread)
python load_test.py

## 5) API test (start the backend on port 8000 first)
python run_sql.py reset_load_data.sql
locust -f locustfile.py --host http://localhost:8000 --headless -u 50 -r 10 -t 2m --csv=results/api_50users

Results are saved in results/.

## 6) Node failure test (stop a node while load is running)
python failure_test.py --duration 120 --stop-at 40 --start-at 80 --container <docker-container-name>
(without --container: stop/start the node yourself when the script prints the message)

## 7) Graphs for the report (reads everything in results/)
python plot_results.py

## 8) Test Member 4's real transaction module (after PR #2 is merged)
Run from the REPO ROOT (not from Testing/):
pip install psycopg2-binary
python Testing/load_test_real.py
Output: Testing/results/load_results_real.csv (max 50 threads: Member 4's pool limit is 60)
Also run once: python Testing/run_sql.py transactions/extra_indexes.sql
WARNING: never run transactions/reset_db.ps1 on the shared cluster (it drops the database).

## 9) Local cluster (3 nodes + HAProxy) on your own machine
cd local-cluster
docker compose up -d
Create the schema (set DATABASE_URL to defaultdb first, because ticket_booking does not exist yet):
  set DATABASE_URL=postgresql://root@localhost:26257/defaultdb?sslmode=disable
  (from the repo root) python Testing/run_sql.py database/schema.sql
                       python Testing/run_sql.py database/indexes.sql
                       python Testing/run_sql.py database/seed.sql
                       python Testing/run_sql.py transactions/extra_indexes.sql
                       python Testing/run_sql.py Testing/load_seed.sql
Then switch DATABASE_URL back to .../ticket_booking?sslmode=disable
Stop everything: docker compose down      (add -v to also delete the data)

## Connection strings
- Member 2's cluster: nodes on localhost:26257/26258/26259, HAProxy on localhost:26260
  DATABASE_URL=postgresql://root@localhost:26260/ticket_booking?sslmode=disable   (use HAProxy for every test)
- local-cluster/ (Member 6): HAProxy on localhost:26257, stats on http://localhost:8404
