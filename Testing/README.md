# Load Testing (Member 6)

## Install
pip install -r requirements.txt

## Set DB connection (through HAProxy)
Windows:   set DATABASE_URL=postgresql://root@localhost:26257/ticket_booking?sslmode=disable
Mac/Linux: export DATABASE_URL=postgresql://root@localhost:26257/ticket_booking?sslmode=disable

## 1) Direct DB load test (contention + spread)
python load_test.py

## 2) API load test (start the backend on port 8000 first)
locust -f locustfile.py --host http://localhost:8000 --headless -u 50 -r 10 -t 2m --csv=results/api_50users

Results are saved in results/.
