
from uuid import UUID
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from database import get_connection

app = FastAPI(
    title="Cinema Ticket Booking System",
    description="Backend API",
    version="1.0.0"
)


class BookingRequest(BaseModel):
    customer_id: UUID
    screening_id: UUID
    seat_id: UUID


@app.get("/")
def home():
    return {
        "message": "Cinema Ticket Booking API is running"
    }


@app.get("/health")
def health():
    return {
        "status": "healthy"
    }


@app.get("/movies")
def get_movies():
    try:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT
                        movie_id,
                        title,
                        genre,
                        duration_minutes,
                        description
                    FROM movies
                    ORDER BY title;
                """)

                rows = cur.fetchall()

                movies = []

                for row in rows:
                    movies.append({
                        "movie_id": str(row[0]),
                        "title": row[1],
                        "genre": row[2],
                        "duration_minutes": row[3],
                        "description": row[4]
                    })

                return movies

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/halls")
def get_halls():
    try:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT
                        hall_id,
                        hall_name,
                        location
                    FROM cinema_halls
                    ORDER BY hall_name;
                """)

                rows = cur.fetchall()

                halls = []

                for row in rows:
                    halls.append({
                        "hall_id": str(row[0]),
                        "hall_name": row[1],
                        "location": row[2]
                    })

                return halls

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/seats")
def get_seats(hall_id: str = None):
    try:
        with get_connection() as conn:
            with conn.cursor() as cur:

                if hall_id:
                    cur.execute("""
                        SELECT
                            seat_id,
                            hall_id,
                            row_label,
                            seat_number,
                            seat_type
                        FROM seats
                        WHERE hall_id = %s
                        ORDER BY row_label, seat_number;
                    """, (hall_id,))
                else:
                    cur.execute("""
                        SELECT
                            seat_id,
                            hall_id,
                            row_label,
                            seat_number,
                            seat_type
                        FROM seats
                        ORDER BY hall_id, row_label, seat_number;
                    """)

                rows = cur.fetchall()

                seats = []

                for row in rows:
                    seats.append({
                        "seat_id": str(row[0]),
                        "hall_id": str(row[1]),
                        "row_label": row[2],
                        "seat_number": row[3],
                        "seat_type": row[4]
                    })

                return seats

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/screenings")
def get_screenings(
    movie_id: UUID = None,
    hall_id: UUID = None
):
    try:
        with get_connection() as conn:
            with conn.cursor() as cur:

                query = """
                    SELECT
                        s.screening_id,
                        s.movie_id,
                        m.title,
                        s.hall_id,
                        h.hall_name,
                        s.start_time,
                        s.end_time,
                        s.ticket_price,
                        s.status
                    FROM screenings s
                    JOIN movies m
                        ON s.movie_id = m.movie_id
                    JOIN cinema_halls h
                        ON s.hall_id = h.hall_id
                """

                conditions = []
                params = []

                if movie_id:
                    conditions.append("s.movie_id = %s")
                    params.append(movie_id)

                if hall_id:
                    conditions.append("s.hall_id = %s")
                    params.append(hall_id)

                if conditions:
                    query += " WHERE " + " AND ".join(conditions)

                query += " ORDER BY s.start_time"

                cur.execute(query, params)

                rows = cur.fetchall()

                screenings = []

                for row in rows:
                    screenings.append({
                        "screening_id": str(row[0]),
                        "movie_id": str(row[1]),
                        "movie_title": row[2],
                        "hall_id": str(row[3]),
                        "hall_name": row[4],
                        "start_time": row[5],
                        "end_time": row[6],
                        "ticket_price": float(row[7]),
                        "status": row[8]
                    })

                return screenings

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/bookings")
def get_bookings():
    try:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT
                        b.booking_id,
                        b.customer_id,
                        c.full_name,
                        c.email,
                        b.screening_id,
                        m.title,
                        h.hall_name,
                        s.start_time,
                        b.booking_date,
                        b.status,
                        b.total_amount
                    FROM bookings b
                    JOIN customers c
                        ON b.customer_id = c.customer_id
                    JOIN screenings s
                        ON b.screening_id = s.screening_id
                    JOIN movies m
                        ON s.movie_id = m.movie_id
                    JOIN cinema_halls h
                        ON s.hall_id = h.hall_id
                    ORDER BY b.booking_date DESC;
                """)

                rows = cur.fetchall()

                bookings = []

                for row in rows:
                    bookings.append({
                        "booking_id": str(row[0]),
                        "customer_id": str(row[1]),
                        "customer_name": row[2],
                        "customer_email": row[3],
                        "screening_id": str(row[4]),
                        "movie_title": row[5],
                        "hall_name": row[6],
                        "screening_start": row[7],
                        "booking_date": row[8],
                        "status": row[9],
                        "total_amount": float(row[10])
                    })

                return bookings

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/bookings/{booking_id}")
def get_booking_details(booking_id: UUID):
    try:
        with get_connection() as conn:
            with conn.cursor() as cur:

                cur.execute("""
                    SELECT
                        b.booking_id,
                        c.full_name,
                        c.email,
                        m.title,
                        h.hall_name,
                        s.start_time,
                        b.booking_date,
                        b.status,
                        b.total_amount
                    FROM bookings b
                    JOIN customers c
                        ON b.customer_id = c.customer_id
                    JOIN screenings s
                        ON b.screening_id = s.screening_id
                    JOIN movies m
                        ON s.movie_id = m.movie_id
                    JOIN cinema_halls h
                        ON s.hall_id = h.hall_id
                    WHERE b.booking_id = %s;
                """, (booking_id,))

                booking = cur.fetchone()

                if booking is None:
                    raise HTTPException(
                        status_code=404,
                        detail="Booking not found"
                    )

                cur.execute("""
                    SELECT
                        bt.ticket_id,
                        bt.price,
                        se.row_label,
                        se.seat_number,
                        se.seat_type
                    FROM booking_tickets bt
                    JOIN seats se
                        ON bt.seat_id = se.seat_id
                    WHERE bt.booking_id = %s;
                """, (booking_id,))

                ticket_rows = cur.fetchall()

                tickets = []

                for row in ticket_rows:
                    tickets.append({
                        "ticket_id": str(row[0]),
                        "price": float(row[1]),
                        "row_label": row[2],
                        "seat_number": row[3],
                        "seat_type": row[4]
                    })

                return {
                    "booking_id": str(booking[0]),
                    "customer_name": booking[1],
                    "customer_email": booking[2],
                    "movie_title": booking[3],
                    "hall_name": booking[4],
                    "screening_start": booking[5],
                    "booking_date": booking[6],
                    "status": booking[7],
                    "total_amount": float(booking[8]),
                    "tickets": tickets
                }

    except HTTPException:
        raise

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/customers/{customer_id}/bookings")
def get_customer_bookings(customer_id: UUID):
    try:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT
                        b.booking_id,
                        b.screening_id,
                        m.title,
                        h.hall_name,
                        s.start_time,
                        b.booking_date,
                        b.status,
                        b.total_amount
                    FROM bookings b
                    JOIN screenings s
                        ON b.screening_id = s.screening_id
                    JOIN movies m
                        ON s.movie_id = m.movie_id
                    JOIN cinema_halls h
                        ON s.hall_id = h.hall_id
                    WHERE b.customer_id = %s
                    ORDER BY b.booking_date DESC;
                """, (customer_id,))

                rows = cur.fetchall()

                bookings = []

                for row in rows:
                    bookings.append({
                        "booking_id": str(row[0]),
                        "screening_id": str(row[1]),
                        "movie_title": row[2],
                        "hall_name": row[3],
                        "screening_start": row[4],
                        "booking_date": row[5],
                        "status": row[6],
                        "total_amount": float(row[7])
                    })

                return bookings

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/bookings")
def create_booking(request: BookingRequest):
    try:
        with get_connection() as conn:
            with conn.cursor() as cur:

                cur.execute("""
                    SELECT customer_id
                    FROM customers
                    WHERE customer_id = %s;
                """, (request.customer_id,))

                if cur.fetchone() is None:
                    raise HTTPException(
                        status_code=404,
                        detail="Customer not found"
                    )

                cur.execute("""
                    SELECT hall_id, ticket_price
                    FROM screenings
                    WHERE screening_id = %s
                    AND status = 'SCHEDULED';
                """, (request.screening_id,))

                screening = cur.fetchone()

                if screening is None:
                    raise HTTPException(
                        status_code=404,
                        detail="Scheduled screening not found"
                    )

                hall_id = screening[0]
                ticket_price = screening[1]

                cur.execute("""
                    SELECT seat_id
                    FROM seats
                    WHERE seat_id = %s
                    AND hall_id = %s;
                """, (request.seat_id, hall_id))

                if cur.fetchone() is None:
                    raise HTTPException(
                        status_code=400,
                        detail="Seat does not belong to this screening hall"
                    )

                cur.execute("""
                    SELECT booking_id
                    FROM seat_reservations
                    WHERE screening_id = %s
                    AND seat_id = %s
                    AND status = 'HELD'
                    AND reserved_until <= now();
                """, (request.screening_id, request.seat_id))

                expired_reservation = cur.fetchone()

                if expired_reservation is not None:
                    expired_booking_id = expired_reservation[0]

                    cur.execute("""
                        UPDATE bookings
                        SET status = 'EXPIRED'
                        WHERE booking_id = %s
                        AND status = 'PENDING';
                    """, (expired_booking_id,))

                    cur.execute("""
                        UPDATE seat_reservations
                        SET
                            status = 'AVAILABLE',
                            booking_id = NULL,
                            reserved_until = NULL,
                            updated_at = now()
                        WHERE screening_id = %s
                        AND seat_id = %s
                        AND status = 'HELD'
                        AND reserved_until <= now();
                    """, (
                        request.screening_id,
                        request.seat_id
                    ))

                cur.execute("""
                    SELECT status
                    FROM seat_reservations
                    WHERE screening_id = %s
                    AND seat_id = %s;
                """, (request.screening_id, request.seat_id))

                reservation = cur.fetchone()

                if reservation is None:
                    raise HTTPException(
                        status_code=404,
                        detail="Seat reservation record not found"
                    )

                if reservation[0] != "AVAILABLE":
                    raise HTTPException(
                        status_code=409,
                        detail="Seat is not available"
                    )

                cur.execute("""
                    INSERT INTO bookings (
                        customer_id,
                        screening_id,
                        status,
                        total_amount
                    )
                    VALUES (%s, %s, 'PENDING', %s)
                    RETURNING booking_id, booking_date;
                """, (
                    request.customer_id,
                    request.screening_id,
                    ticket_price
                ))

                booking = cur.fetchone()
                booking_id = booking[0]

                cur.execute("""
                    UPDATE seat_reservations
                    SET
                        status = 'HELD',
                        booking_id = %s,
                        reserved_until = now() + INTERVAL '10 minutes',
                        updated_at = now()
                    WHERE screening_id = %s
                    AND seat_id = %s;
                """, (
                    booking_id,
                    request.screening_id,
                    request.seat_id
                ))

                cur.execute("""
                    INSERT INTO booking_tickets (
                        booking_id,
                        screening_id,
                        seat_id,
                        price
                    )
                    VALUES (%s, %s, %s, %s)
                    RETURNING ticket_id;
                """, (
                    booking_id,
                    request.screening_id,
                    request.seat_id,
                    ticket_price
                ))

                ticket = cur.fetchone()

                return {
                    "message": "Booking created successfully",
                    "booking_id": str(booking_id),
                    "ticket_id": str(ticket[0]),
                    "customer_id": str(request.customer_id),
                    "screening_id": str(request.screening_id),
                    "seat_id": str(request.seat_id),
                    "status": "PENDING",
                    "reservation_status": "HELD",
                    "ticket_price": float(ticket_price)
                }

    except HTTPException:
        raise

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
