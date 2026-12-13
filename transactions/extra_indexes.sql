CREATE INDEX IF NOT EXISTS idx_reservations_booking
    ON seat_reservations (booking_id);