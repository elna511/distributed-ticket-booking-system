import random, requests
from locust import HttpUser, task, between, events

SCREENINGS, SEATS_BY_HALL, CUSTOMERS = [], {}, []
HOT_SEATS = 5

@events.test_start.add_listener
def load_data(environment, **kw):
    host = environment.host
    SCREENINGS[:] = requests.get(f"{host}/screenings").json()
    for hid in {s["hall_id"] for s in SCREENINGS}:
        SEATS_BY_HALL[hid] = [x["seat_id"] for x in requests.get(f"{host}/seats", params={"hall_id": hid}).json()]
    CUSTOMERS[:] = list({b["customer_id"] for b in requests.get(f"{host}/bookings").json()})

class CinemaUser(HttpUser):
    wait_time = between(0.1, 1)

    @task(8)
    def browse(self):
        self.client.get("/movies")
        self.client.get("/screenings")

    @task(2)
    def book(self):
        s = random.choice(SCREENINGS)
        seats = SEATS_BY_HALL[s["hall_id"]]
        seat = random.choice(seats[:HOT_SEATS]) if random.random() < 0.5 else random.choice(seats)
        with self.client.post("/bookings", name="POST /bookings", catch_response=True, json={
            "customer_id": random.choice(CUSTOMERS),
            "screening_id": s["screening_id"], "seat_id": seat}) as r:
            if r.status_code in (200, 201, 409):
                r.success()
            else:
                r.failure(f"{r.status_code}: {r.text[:100]}")
