class BookingError(Exception):
    """Base error, returned to the client with its status code."""

    status_code = 400


class NotFoundError(BookingError):
    status_code = 404


class SlotConflictError(BookingError):
    status_code = 409
