
-- ============================================
-- CINEMA TICKET BOOKING SYSTEM
-- Database indexes
-- ============================================

USE ticket_booking;

-- Find a customer's bookings, newest first
CREATE INDEX idx_bookings_customer_date
ON bookings (customer_id, booking_date DESC);

-- Find screenings for a particular movie
CREATE INDEX idx_screenings_movie_time
ON screenings (movie_id, start_time);

-- Find screenings scheduled in a particular hall
CREATE INDEX idx_screenings_hall_time
ON screenings (hall_id, start_time);

-- Find expired or expiring temporary reservations
CREATE INDEX idx_reservations_status_expiration
ON seat_reservations (status, reserved_until);

-- Find tickets associated with a screening
CREATE INDEX idx_tickets_screening_seat
ON booking_tickets (screening_id, seat_id);
