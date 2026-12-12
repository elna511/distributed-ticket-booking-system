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
