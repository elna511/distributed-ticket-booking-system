-- ============================================
-- LOAD TEST DATA (Member 6)
-- Run AFTER schema.sql, indexes.sql, seed.sql
-- Adds: 200 customers, 1 big hall (200 seats), 3 screenings (600 seat rows)
-- Does not touch the original seed data.
-- ============================================

USE ticket_booking;

-- 200 customers with predictable IDs: f0000000-0000-4000-8000-000000000001 ... 000000000200
INSERT INTO customers (customer_id, full_name, email, phone)
SELECT
    ('f0000000-0000-4000-8000-' || lpad(i::STRING, 12, '0'))::UUID,
    'Load User ' || i::STRING,
    'loadtest' || i::STRING || '@example.com',
    '010' || lpad(i::STRING, 8, '0')
FROM generate_series(1, 200) AS g(i);

-- One big hall
INSERT INTO cinema_halls (hall_id, hall_name, location)
VALUES ('c0ffee00-0000-4000-8000-000000000001', 'Load Test Hall', 'Load Test');

-- 10 rows (A-J) x 20 seats = 200 seats
INSERT INTO seats (hall_id, row_label, seat_number)
SELECT 'c0ffee00-0000-4000-8000-000000000001'::UUID, chr(64 + r), n
FROM generate_series(1, 10) AS rr(r), generate_series(1, 20) AS nn(n);

-- 3 screenings in that hall
INSERT INTO screenings (screening_id, movie_id, hall_id, start_time, end_time, ticket_price, status)
VALUES
('a1000000-0000-4000-8000-000000000001', 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',
 'c0ffee00-0000-4000-8000-000000000001', '2027-02-01 18:00:00+02', '2027-02-01 20:00:00+02', 100.00, 'SCHEDULED'),
('a1000000-0000-4000-8000-000000000002', 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb',
 'c0ffee00-0000-4000-8000-000000000001', '2027-02-02 18:00:00+02', '2027-02-02 19:30:00+02', 80.00, 'SCHEDULED'),
('a1000000-0000-4000-8000-000000000003', 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',
 'c0ffee00-0000-4000-8000-000000000001', '2027-02-03 18:00:00+02', '2027-02-03 20:00:00+02', 100.00, 'SCHEDULED');

-- One AVAILABLE reservation row per (screening, seat)
INSERT INTO seat_reservations (screening_id, hall_id, seat_id, status)
SELECT s.screening_id, s.hall_id, se.seat_id, 'AVAILABLE'
FROM screenings s
JOIN seats se ON se.hall_id = s.hall_id
WHERE s.hall_id = 'c0ffee00-0000-4000-8000-000000000001'::UUID;
