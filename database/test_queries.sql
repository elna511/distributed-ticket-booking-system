
-- ============================================
-- CINEMA TICKET BOOKING SYSTEM
-- Database Testing Queries
-- ============================================

USE ticket_booking;


-- 1. Display all customers
SELECT *
FROM customers;


-- 2. Display all movies
SELECT *
FROM movies;


-- 3. Display screenings with their movie and hall
SELECT
    s.screening_id,
    m.title AS movie_title,
    h.hall_name,
    s.start_time,
    s.end_time,
    s.ticket_price,
    s.status
FROM screenings s
JOIN movies m
    ON s.movie_id = m.movie_id
JOIN cinema_halls h
    ON s.hall_id = h.hall_id;


-- 4. Display available seats for a screening
SELECT
    sr.screening_id,
    se.row_label,
    se.seat_number,
    se.seat_type,
    sr.status
FROM seat_reservations sr
JOIN seats se
    ON sr.seat_id = se.seat_id
WHERE sr.screening_id =
    '10101010-1010-4101-8101-101010101010'
AND (
    sr.status = 'AVAILABLE'
    OR (
        sr.status = 'HELD'
        AND sr.reserved_until <= now()
    )
)
ORDER BY se.row_label, se.seat_number;


-- 5. Display customer booking history
SELECT
    c.full_name,
    b.booking_id,
    m.title AS movie_title,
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
ORDER BY b.booking_date DESC;

-- 6. Display tickets belonging to each booking
SELECT
    b.booking_id,
    c.full_name,
    m.title AS movie_title,
    se.row_label,
    se.seat_number,
    bt.price
FROM booking_tickets bt
JOIN bookings b
    ON bt.booking_id = b.booking_id
JOIN customers c
    ON b.customer_id = c.customer_id
JOIN screenings s
    ON bt.screening_id = s.screening_id
JOIN movies m
    ON s.movie_id = m.movie_id
JOIN seats se
    ON bt.seat_id = se.seat_id;


-- 7. Count available, held, and booked seats
SELECT
    screening_id,
    status,
    COUNT(*) AS seat_count
FROM seat_reservations
GROUP BY screening_id, status
ORDER BY screening_id, status;


-- 8. Find expired reservations
SELECT
    reservation_id,
    screening_id,
    seat_id,
    booking_id,
    reserved_until
FROM seat_reservations
WHERE status = 'HELD'
AND reserved_until <= now();


-- 9. Calculate total confirmed bookings per customer
SELECT
    c.customer_id,
    c.full_name,
    COUNT(b.booking_id) AS confirmed_booking_count,
    COALESCE(SUM(b.total_amount), 0) AS total_spent
FROM customers c
LEFT JOIN bookings b
    ON c.customer_id = b.customer_id
    AND b.status = 'CONFIRMED'
GROUP BY c.customer_id, c.full_name;


-- 10. Check for duplicate seat reservations
-- Expected result: zero rows
SELECT
    screening_id,
    seat_id,
    COUNT(*) AS reservation_count
FROM seat_reservations
GROUP BY screening_id, seat_id
HAVING COUNT(*) > 1;


-- 11. Check for confirmed bookings without tickets
-- Expected result: zero rows for bookings that should have tickets
SELECT b.booking_id
FROM bookings b
LEFT JOIN booking_tickets bt
    ON b.booking_id = bt.booking_id
WHERE b.status = 'CONFIRMED'
GROUP BY b.booking_id
HAVING COUNT(bt.ticket_id) = 0;


-- 12. Check reservation-to-booking consistency
-- Expected result: zero rows
SELECT sr.reservation_id
FROM seat_reservations sr
LEFT JOIN bookings b
    ON sr.booking_id = b.booking_id
    AND sr.screening_id = b.screening_id
WHERE sr.booking_id IS NOT NULL
AND b.booking_id IS NULL;
