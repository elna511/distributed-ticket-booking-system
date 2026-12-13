class BookingError(Exception):
    """Base class for all booking problems."""

class SeatUnavailable(BookingError):
    """One or more seats are already held or booked."""

class HoldExpired(BookingError):
    """The 10-minute hold ran out before confirmation."""

class BookingNotFound(BookingError):
    """Booking or screening does not exist (or is not allowed)."""

class IdempotencyConflict(BookingError):
    """Same idempotency key was reused for a different request."""