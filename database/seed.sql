
-- ============================================
-- CINEMA TICKET BOOKING SYSTEM
-- Sample / Seed Data
-- CockroachDB v23.1
-- Run after schema.sql
-- ============================================

USE ticket_booking;

-- ============================================
-- 1. CUSTOMERS
-- ============================================

INSERT INTO customers
(customer_id, full_name, email, phone)
VALUES
('11111111-1111-4111-8111-111111111111',
 'Ahmed Hassan', 'ahmed@example.com', '01012345678'),

('22222222-2222-4222-8222-222222222222',
 'Mariam Ali', 'mariam@example.com', '01098765432'),

('33333333-3333-4333-8333-333333333333',
 'Omar Mohamed', 'omar@example.com', '01112345678');


-- ============================================
-- 2. MOVIES
-- ============================================

INSERT INTO movies
(movie_id, title, genre, duration_minutes, description)
VALUES
('aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',
 'The Adventure', 'Action', 120,
 'An action and adventure movie.'),

('bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb',
 'The Mystery', 'Mystery', 90,
 'A mystery movie full of surprises.');


-- ============================================
-- 3. CINEMA HALLS
-- ============================================

INSERT INTO cinema_halls
(hall_id, hall_name, location)
VALUES
('cccccccc-cccc-4ccc-8ccc-cccccccccccc',
 'Hall 1', 'Alexandria Cinema');


-- ============================================
-- 4. SEATS
-- ============================================

INSERT INTO seats
(seat_id, hall_id, row_label, seat_number, seat_type)
VALUES
('dddddddd-dddd-4ddd-8ddd-dddddddddddd',
 'cccccccc-cccc-4ccc-8ccc-cccccccccccc',
 'A', 1, 'STANDARD'),

('eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee',
 'cccccccc-cccc-4ccc-8ccc-cccccccccccc',
 'A', 2, 'STANDARD'),

('ffffffff-ffff-4fff-8fff-ffffffffffff',
 'cccccccc-cccc-4ccc-8ccc-cccccccccccc',
 'A', 3, 'PREMIUM');


-- ============================================
-- 5. SCREENINGS
-- ============================================

INSERT INTO screenings
(screening_id, movie_id, hall_id,
 start_time, end_time, ticket_price, status)
VALUES
('10101010-1010-4101-8101-101010101010',
 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',
 'cccccccc-cccc-4ccc-8ccc-cccccccccccc',
 '2027-01-10 18:00:00+02:00',
 '2027-01-10 20:00:00+02:00',
 100.00, 'SCHEDULED'),

('20202020-2020-4202-8202-202020202020',
 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb',
 'cccccccc-cccc-4ccc-8ccc-cccccccccccc',
 '2027-01-10 21:00:00+02:00',
 '2027-01-10 22:30:00+02:00',
 80.00, 'SCHEDULED');


-- ============================================
-- 6. BOOKINGS
-- ============================================

INSERT INTO bookings
(booking_id, customer_id, screening_id,
 booking_date, status, total_amount, idempotency_key)
VALUES
-- Confirmed booking for seat A1
('44444444-4444-4444-8444-444444444444',
 '11111111-1111-4111-8111-111111111111',
 '10101010-1010-4101-8101-101010101010',
 now(), 'CONFIRMED', 100.00, 'DEMO-BOOKING-001'),

-- Pending booking for seat A2
('55555555-5555-4555-8555-555555555555',
 '22222222-2222-4222-8222-222222222222',
 '10101010-1010-4101-8101-101010101010',
 now(), 'PENDING', 100.00, 'DEMO-BOOKING-002');


-- ============================================
-- 7. SEAT RESERVATIONS
-- ============================================

-- Screening 1: The Adventure
INSERT INTO seat_reservations
(reservation_id, screening_id, hall_id, seat_id,
 booking_id, status, reserved_until)
VALUES

-- Seat A1 is booked
('66666666-6666-4666-8666-666666666661',
 '10101010-1010-4101-8101-101010101010',
 'cccccccc-cccc-4ccc-8ccc-cccccccccccc',
 'dddddddd-dddd-4ddd-8ddd-dddddddddddd',
 '44444444-4444-4444-8444-444444444444',
 'BOOKED', NULL),

-- Seat A2 is temporarily held for 10 minutes
('66666666-6666-4666-8666-666666666662',
 '10101010-1010-4101-8101-101010101010',
 'cccccccc-cccc-4ccc-8ccc-cccccccccccc',
 'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee',
 '55555555-5555-4555-8555-555555555555',
 'HELD', now() + INTERVAL '10 minutes'),

-- Seat A3 is available
('66666666-6666-4666-8666-666666666663',
 '10101010-1010-4101-8101-101010101010',
 'cccccccc-cccc-4ccc-8ccc-cccccccccccc',
 'ffffffff-ffff-4fff-8fff-ffffffffffff',
 NULL, 'AVAILABLE', NULL);


-- Screening 2: The Mystery
INSERT INTO seat_reservations
(reservation_id, screening_id, hall_id, seat_id,
 booking_id, status, reserved_until)
VALUES

('77777777-7777-4777-8777-777777777771',
 '20202020-2020-4202-8202-202020202020',
 'cccccccc-cccc-4ccc-8ccc-cccccccccccc',
 'dddddddd-dddd-4ddd-8ddd-dddddddddddd',
 NULL, 'AVAILABLE', NULL),

('77777777-7777-4777-8777-777777777772',
 '20202020-2020-4202-8202-202020202020',
 'cccccccc-cccc-4ccc-8ccc-cccccccccccc',
 'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee',
 NULL, 'AVAILABLE', NULL),

('77777777-7777-4777-8777-777777777773',
 '20202020-2020-4202-8202-202020202020',
 'cccccccc-cccc-4ccc-8ccc-cccccccccccc',
 'ffffffff-ffff-4fff-8fff-ffffffffffff',
 NULL, 'AVAILABLE', NULL);


-- ============================================
-- 8. BOOKING TICKETS
-- ============================================

-- Only confirmed bookings receive confirmed tickets
INSERT INTO booking_tickets
(ticket_id, booking_id, screening_id, seat_id, price)
VALUES
('88888888-8888-4888-8888-888888888888',
 '44444444-4444-4444-8444-444444444444',
 '10101010-1010-4101-8101-101010101010',
 'dddddddd-dddd-4ddd-8ddd-dddddddddddd',
 100.00);


