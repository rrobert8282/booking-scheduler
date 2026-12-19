# Appointment Scheduler API

A multi-tenant REST API for appointment-based small businesses (salons, tutors and similar).

**Live API:** https://booking-scheduler-5dct.onrender.com ([docs](https://booking-scheduler-5dct.onrender.com/docs)). It runs on Render's free tier, so the first request after idle time is slow.

Businesses define staff, services and weekly availability. Clients look up open slots and book without an account.

**Stack:** Python 3.12, FastAPI, SQLAlchemy 2.0, PostgreSQL (Neon), Alembic, JWT (PyJWT) and bcrypt.

```
app/
├── models/       # database tables
├── schemas/      # request and response shapes
├── routers/      # HTTP routes
├── services/     # availability and booking rules
├── auth/         # JWT and password hashing
└── core/         # exceptions
```

## No double-booking

Postgres itself rejects overlapping bookings, so concurrent requests cannot race:

```sql
ALTER TABLE bookings
ADD CONSTRAINT no_overlapping_bookings
EXCLUDE USING gist (
    staff_id WITH =,
    tstzrange(start_at, end_at) WITH &&
)
WHERE (status != 'cancelled');
```

The API returns `409 Conflict` when the constraint is violated.

## Availability

Open slots are computed per request: the staff member's hours for that day, in the business's timezone, minus existing bookings and buffers. Between two bookings the longer buffer applies. Creating or rescheduling a booking enforces the same hours and buffers. Slots are returned in UTC and local time. `zoneinfo` handles daylight saving.

## Per-business settings

- `Business.settings`: `slot_increment_minutes` (default 15) and `cancellation_window_hours` (default 0), the notice needed to cancel or reschedule.
- `Booking.custom_fields`: any extra data a business needs, up to 20 fields and 4000 characters as JSON.

Other keys in `settings` are never returned by the API.

## API overview

| Method | Endpoint | Auth required | Description |
|---|---|---|---|
| POST | `/auth/signup` | No | Register a business, returns a JWT |
| POST | `/auth/login` | No | Log in, returns a JWT |
| POST | `/staff` | Yes | Create a staff member under the authenticated business |
| POST | `/services` | Yes | Create a service (with duration and buffer times) |
| POST | `/availability-rules` | Yes | Define a recurring weekly availability window for a staff member |
| PUT | `/staff/{id}/working-hours` | Yes | Replace a staff member's working week |
| PUT | `/services/{id}/buffers` | Yes | Set a service's buffer times |
| GET | `/availability` | No | Get open slots for a staff member, service, and date |
| GET | `/bookings` | Yes | List the business's bookings, earliest first, with service and staff names (filters: `start_from`, `start_before`, `status`, `limit`) |
| POST | `/bookings` | No | Create a booking |
| GET | `/bookings/{id}` | Yes | Look up a booking |
| PATCH | `/bookings/{id}/cancel` | Yes | Cancel a booking |
| PATCH | `/bookings/{id}/reschedule` | Yes | Reschedule to a new time (preserves history) |

Clients can look up slots and book without an account. Only the business can view or change bookings, and only its own.

## Limits

Signups, logins and public bookings are rate limited (`app/rate_limit.py`). Past the limit the API answers 429 with a `Retry-After` header. Passwords need 15 to 72 characters.

## Running locally

```bash
python3 -m venv venv
./venv/bin/pip install -r requirements.txt
cp .env.example .env      # set DATABASE_URL and JWT_SECRET (32+ characters)
./venv/bin/alembic upgrade head
./venv/bin/uvicorn app.main:app --reload
```

Interactive docs: http://127.0.0.1:8000/docs

## Tests

```bash
createdb booking_test
./venv/bin/pip install -r requirements-dev.txt
TEST_DATABASE_URL=postgresql://localhost/booking_test ./venv/bin/python -m pytest
```

Tests need PostgreSQL and delete all data in `TEST_DATABASE_URL`, so its name must end in `_test`. They never use `DATABASE_URL`.

## Future work

- Non-recurring/manual schedules for staff whose availability doesn't fit a weekly pattern (e.g. a tutor who sets availability week-by-week)
- Temporary slot holding during a multi-step checkout flow (to prevent a slot being taken mid-booking)
- Split shifts (multiple availability windows per staff member per day)
- Per-staff login (currently one login per business, managing all staff)
- Multi-resource bookings (e.g. an appointment requiring two staff members simultaneously)
- Automated migration running as part of deployment (currently run manually via `alembic upgrade head`)
- Email/SMS notifications and reminders
- Payment integration

## Author

Built by Roberto Reyna ([rrobert8282](https://github.com/rrobert8282)).
