import random, requests
from locust import HttpUser, task, between, events

LOAD_HALL = "c0ffee00-0000-4000-8000-000000000001"   # created by load_seed.sql
CUSTOMERS = [f"f0000000-0000-4000-8000-{i:012d}" for i in range(1, 201)]
SCREENINGS, SEATS = [], []
HOT_SEATS = 5   # small set of seats to force contention

@events.test_start.add_listener
def load_data(environment, **kw):
    host = environment.host
    SCREENINGS[:] = [s for s in requests.get(f"{host}/screenings").json() if s["hall_id"] == LOAD_HALL]
    SEATS[:] = [x["seat_id"] for x in requests.get(f"{host}/seats", params={"hall_id": LOAD_HALL}).json()]
    if not SCREENINGS or not SEATS:
        raise SystemExit("Load data missing. Run: python run_sql.py load_seed.sql")

class CinemaUser(HttpUser):
    wait_time = between(0.1, 1)

    @task(8)
    def browse(self):
        self.client.get("/movies")
        self.client.get("/screenings")

    @task(2)
    def book(self):
        s = random.choice(SCREENINGS)
        seat = random.choice(SEATS[:HOT_SEATS]) if random.random() < 0.5 else random.choice(SEATS)
        with self.client.post("/bookings", name="POST /bookings", catch_response=True, json={
            "customer_id": random.choice(CUSTOMERS),
            "screening_id": s["screening_id"], "seat_id": seat}) as r:
            if r.status_code in (200, 201, 409):     # 409 = seat taken (expected)
                r.success()
            else:
                r.failure(f"{r.status_code}: {r.text[:100]}")
