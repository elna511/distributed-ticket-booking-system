

-- ============================================
-- CINEMA TICKET BOOKING SYSTEM
-- Database schema
-- CockroachDB v23.1
-- ============================================

-- 1. Create and select the database
CREATE DATABASE IF NOT EXISTS ticket_booking;
USE ticket_booking;


-- ============================================
-- 2. CUSTOMERS
-- ============================================

CREATE TABLE customers (
    customer_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    full_name VARCHAR(150) NOT NULL,
    email VARCHAR(255) NOT NULL UNIQUE,
    phone VARCHAR(30),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);


-- ============================================
-- 3. MOVIES
-- ============================================

CREATE TABLE movies (
    movie_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    title VARCHAR(200) NOT NULL,
    genre VARCHAR(100),
    duration_minutes INT NOT NULL,
    description TEXT,

    CONSTRAINT chk_movie_duration
        CHECK (duration_minutes > 0)
);


-- ============================================
-- 4. CINEMA HALLS
-- ============================================

CREATE TABLE cinema_halls (
    hall_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    hall_name VARCHAR(100) NOT NULL,
    location VARCHAR(200)
);


-- ============================================
-- 5. SEATS
-- ============================================

CREATE TABLE seats (
    seat_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    hall_id UUID NOT NULL,
    row_label VARCHAR(10) NOT NULL,
    seat_number INT NOT NULL,
    seat_type VARCHAR(30) NOT NULL DEFAULT 'STANDARD',

    CONSTRAINT fk_seats_hall
        FOREIGN KEY (hall_id)
        REFERENCES cinema_halls(hall_id),

    CONSTRAINT uq_seat_position
        UNIQUE (hall_id, row_label, seat_number),

    -- Required as a referenced composite key
    CONSTRAINT uq_seat_hall
        UNIQUE (seat_id, hall_id),

    CONSTRAINT chk_seat_number
        CHECK (seat_number > 0),

    CONSTRAINT chk_seat_type
        CHECK (seat_type IN ('STANDARD', 'PREMIUM', 'ACCESSIBLE'))
);


-- ============================================
-- 6. SCREENINGS
-- ============================================

CREATE TABLE screenings (
    screening_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    movie_id UUID NOT NULL,
    hall_id UUID NOT NULL,
    start_time TIMESTAMPTZ NOT NULL,
    end_time TIMESTAMPTZ NOT NULL,
    ticket_price DECIMAL(10,2) NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'SCHEDULED',

    CONSTRAINT fk_screenings_movie
        FOREIGN KEY (movie_id)
        REFERENCES movies(movie_id),

    CONSTRAINT fk_screenings_hall
        FOREIGN KEY (hall_id)
        REFERENCES cinema_halls(hall_id),

    -- Required as a referenced composite key
    CONSTRAINT uq_screening_hall
        UNIQUE (screening_id, hall_id),

    CONSTRAINT chk_screening_time
        CHECK (end_time > start_time),

    CONSTRAINT chk_ticket_price
        CHECK (ticket_price >= 0),

    CONSTRAINT chk_screening_status
        CHECK (status IN ('SCHEDULED', 'CANCELLED', 'COMPLETED'))
);


-- ============================================
-- 7. BOOKINGS
-- ============================================

CREATE TABLE bookings (
    booking_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    customer_id UUID NOT NULL,
    screening_id UUID NOT NULL,
    booking_date TIMESTAMPTZ NOT NULL DEFAULT now(),
    status VARCHAR(20) NOT NULL DEFAULT 'PENDING',
    total_amount DECIMAL(10,2) NOT NULL DEFAULT 0,
    idempotency_key VARCHAR(100),

    CONSTRAINT fk_bookings_customer
        FOREIGN KEY (customer_id)
        REFERENCES customers(customer_id),

    CONSTRAINT fk_bookings_screening
        FOREIGN KEY (screening_id)
        REFERENCES screenings(screening_id),

    -- Required for reservations and tickets
    CONSTRAINT uq_booking_screening
        UNIQUE (booking_id, screening_id),

    CONSTRAINT chk_booking_status
        CHECK (status IN ('PENDING', 'CONFIRMED', 'CANCELLED', 'EXPIRED')),

    CONSTRAINT chk_booking_amount
        CHECK (total_amount >= 0),

    CONSTRAINT uq_booking_idempotency
        UNIQUE (customer_id, idempotency_key)
);


-- ============================================
-- 8. SEAT RESERVATIONS
-- ============================================

CREATE TABLE seat_reservations (
    reservation_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    screening_id UUID NOT NULL,
    hall_id UUID NOT NULL,
    seat_id UUID NOT NULL,
    booking_id UUID,
    status VARCHAR(20) NOT NULL DEFAULT 'AVAILABLE',
    reserved_until TIMESTAMPTZ,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT fk_reservation_screening_hall
        FOREIGN KEY (screening_id, hall_id)
        REFERENCES screenings(screening_id, hall_id),

    CONSTRAINT fk_reservation_seat_hall
        FOREIGN KEY (seat_id, hall_id)
        REFERENCES seats(seat_id, hall_id),

    CONSTRAINT fk_reservation_booking
        FOREIGN KEY (booking_id, screening_id)
        REFERENCES bookings(booking_id, screening_id),

    CONSTRAINT uq_screening_seat
        UNIQUE (screening_id, seat_id),

    CONSTRAINT chk_reservation_status
        CHECK (status IN ('AVAILABLE', 'HELD', 'BOOKED')),

    CONSTRAINT chk_reservation_state
        CHECK (
            (status = 'AVAILABLE'
                AND booking_id IS NULL
                AND reserved_until IS NULL)
            OR
            (status = 'HELD'
                AND booking_id IS NOT NULL
                AND reserved_until IS NOT NULL)
            OR
            (status = 'BOOKED'
                AND booking_id IS NOT NULL
                AND reserved_until IS NULL)
        )
);


-- ============================================
-- 9. BOOKING TICKETS
-- ============================================

CREATE TABLE booking_tickets (
    ticket_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    booking_id UUID NOT NULL,
    screening_id UUID NOT NULL,
    seat_id UUID NOT NULL,
    price DECIMAL(10,2) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT fk_ticket_booking
        FOREIGN KEY (booking_id, screening_id)
        REFERENCES bookings(booking_id, screening_id),

    CONSTRAINT fk_ticket_reservation
        FOREIGN KEY (screening_id, seat_id)
        REFERENCES seat_reservations(screening_id, seat_id),

    CONSTRAINT uq_booking_ticket_seat
        UNIQUE (booking_id, seat_id),

    CONSTRAINT chk_ticket_price
        CHECK (price >= 0)
);



