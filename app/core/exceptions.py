class SlotConflictError(Exception):
    """Raised when a requested booking time overlaps an existing booking
    for the same staff member (including buffer time)."""
    pass


class BookingNotFoundError(Exception):
    pass


class InvalidBookingStateError(Exception):
    """Raised when an action (cancel, reschedule) is attempted on a
    booking in a state that doesn't allow it, e.g. cancelling an
    already-cancelled booking."""
    pass
