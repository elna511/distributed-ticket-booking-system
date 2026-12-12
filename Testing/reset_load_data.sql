-- Resets ONLY the load-test hall: removes its bookings/tickets and frees its seats.
-- Run this between API (Locust) tests.
USE ticket_booking;

DELETE FROM booking_tickets
WHERE screening_id IN (SELECT screening_id FROM screenings WHERE hall_id = 'c0ffee00-0000-4000-8000-000000000001');

UPDATE seat_reservations
SET status = 'AVAILABLE', booking_id = NULL, reserved_until = NULL, updated_at = now()
WHERE hall_id = 'c0ffee00-0000-4000-8000-000000000001';

DELETE FROM bookings
WHERE screening_id IN (SELECT screening_id FROM screenings WHERE hall_id = 'c0ffee00-0000-4000-8000-000000000001');
