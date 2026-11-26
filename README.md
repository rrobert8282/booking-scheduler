# Appointment Scheduler API

A multi-tenant REST API for appointment-based small service businesses (salons, tutors, and similar). Built as a portfolio project, with the goal of eventually running a real small business's actual booking needs.

**Live API:** https://booking-scheduler-5dct.onrender.com
**Interactive docs (Swagger):** https://booking-scheduler-5dct.onrender.com/docs
**Repo:** https://github.com/rrobert8282/booking-scheduler

> Note: the API is hosted on Render's free tier, which spins down after inactivity. The first request after idle time may take 10-30 seconds to respond while the service wakes up.

## What this is

Businesses define staff, services, and recurring weekly availability. Clients look up open slots and book appointments, with the system automatically handling buffer time between appointments, timezone conversion, and conflict prevention. Business owners manage everything through an authenticated account; booking and availability lookups are public, so clients don't need accounts to book.

## Architecture

- **FastAPI** — HTTP layer, request/response validation
- **SQLAlchemy 2.0 + PostgreSQL (hosted on Neon)** — data layer
- **Alembic** — versioned schema migrations
- **JWT (python-jose) + bcrypt** — business authentication
- **`zoneinfo`** — timezone-correct, DST-safe conversions between UTC and business-local time

The codebase is layered deliberately: routers stay thin (HTTP concerns only), services hold all business logic (conflict detection, availability generation, cancellation rules), and models describe data only. This keeps the availability algorithm and booking logic independently testable without spinning up HTTP.
app/
├── models/       # SQLAlchemy ORM classes
├── schemas/      # Pydantic request/response shapes
├── routers/      # FastAPI route handlers (thin)
├── services/     # business logic (availability engine, booking rules)
├── auth/         # JWT + password hashing
└── core/         # custom exceptions
## The core guarantee: no double-booking, enforced by the database

Rather than relying solely on application-level checks (which can race — two clients booking the same slot within milliseconds of each other), conflict prevention is enforced directly in Postgres via an exclusion constraint:

```sql
ALTER TABLE bookings
ADD CONSTRAINT no_overlapping_bookings
EXCLUDE USING gist (
    staff_id WITH =,
    tstzrange(start_at, end_at) WITH &&
)
WHERE (status != 'cancelled');
```

This means two overlapping bookings for the same staff member are **structurally impossible** to insert, regardless of what the application code does or how many requests arrive simultaneously. The API layer catches the resulting constraint violation and returns a clean `409 Conflict` rather than a raw database error.

## Availability engine

Availability is computed on demand, not pre-generated and stored:

1. The requested date is anchored in the **business's** timezone (not the server's, not the client's) — this matters because a business's calendar day doesn't align with UTC's calendar day.
2. Candidate start times are generated on a fixed grid (default: every 15 minutes, configurable per business), independent of any single service's duration — this makes better use of gaps between bookings than stepping by duration would.
3. Existing bookings for that staff member are fetched (indexed by `staff_id` + `start_at`), each expanded by that booking's service's buffer time.
4. Candidates overlapping any occupied window are filtered out.
5. Remaining slots are returned in both UTC and business-local time, so clients don't need to do their own timezone math.

All timezone math uses Python's `zoneinfo`, which correctly accounts for DST transitions on a per-date basis — no hardcoded offsets anywhere.

## Configurable per-business behavior

Rather than a rigid schema or a fragile dynamic-schema system, business-specific variation is handled two ways:

- **`Business.settings`** (JSONB) — behavioral config, e.g. `slot_increment_minutes`, `cancellation_window_hours`. Changing behavior for a business doesn't require a code change or migration.
- **`Booking.custom_fields`** (JSONB) — an escape hatch for genuinely business-specific data (e.g. a tutor's "grade_level") that doesn't warrant a dedicated column.

## API overview

Full interactive documentation with request/response schemas is available at [`/docs`](https://booking-scheduler-5dct.onrender.com/docs). Core endpoints:

| Method | Endpoint | Auth required | Description |
|---|---|---|---|
| POST | `/auth/signup` | No | Register a business, returns a JWT |
| POST | `/auth/login` | No | Log in, returns a JWT |
| POST | `/staff` | Yes | Create a staff member under the authenticated business |
| POST | `/services` | Yes | Create a service (with duration and buffer times) |
| POST | `/availability-rules` | Yes | Define a recurring weekly availability window for a staff member |
| GET | `/availability` | No | Get open slots for a staff member, service, and date |
| GET | `/bookings` | Yes | List the business's bookings, earliest first, with service and staff names (filters: `start_from`, `start_before`, `status`, `limit`) |
| POST | `/bookings` | No | Create a booking |
| GET | `/bookings/{id}` | No | Look up a booking |
| PATCH | `/bookings/{id}/cancel` | No | Cancel a booking |
| PATCH | `/bookings/{id}/reschedule` | No | Reschedule to a new time (preserves history) |

Booking/availability endpoints are intentionally public (except the business's own list of bookings) — clients shouldn't need an account to book an appointment. Management endpoints (creating staff, services, or rules) require a business's JWT and are automatically scoped to that business.

## Running locally

```bash
python3 -m venv venv
./venv/bin/pip install -r requirements.txt

# create a .env file with:
# DATABASE_URL=postgresql://...
# JWT_SECRET=<generate with: python3 -c "import secrets; print(secrets.token_hex(32))">
# JWT_ALGORITHM=HS256
# ACCESS_TOKEN_EXPIRE_MINUTES=60

./venv/bin/alembic upgrade head
./venv/bin/uvicorn app.main:app --reload
```

Visit `http://127.0.0.1:8000/docs` for interactive API docs.

## Testing

```bash
./venv/bin/pytest
```

Unit tests cover the availability engine in isolation (no HTTP layer), including a DST-boundary date case. `tests/test_list_bookings.py` goes through the HTTP layer and writes to the database in `DATABASE_URL` (removing what it wrote afterwards), so run it against a development database, never production. Conflict detection, cancellation windows, and reschedule behavior were additionally verified end-to-end via live API calls during development.

## MVP scope vs. future work

**Built:**
- Recurring weekly availability rules per staff member
- Timezone-aware, DST-safe availability computation
- Buffer time between appointments
- Database-enforced conflict prevention (no double-booking, race-condition-safe)
- Cancellation with configurable notice-period requirements
- Reschedule with full history (linked via `rescheduled_from_id`)
- Business authentication (JWT), scoped management endpoints
- Per-business configurable behavior via JSONB settings, with a JSONB escape hatch for arbitrary custom fields

**Explicit future work:**
- Non-recurring/manual schedules for staff whose availability doesn't fit a weekly pattern (e.g. a tutor who sets availability week-by-week)
- Temporary slot holding during a multi-step checkout flow (to prevent a slot being taken mid-booking)
- Split shifts (multiple availability windows per staff member per day)
- Per-staff login (currently one login per business, managing all staff)
- Multi-resource bookings (e.g. an appointment requiring two staff members simultaneously)
- Automated migration running as part of deployment (currently run manually via `alembic upgrade head`)
- Email/SMS notifications and reminders
- Payment integration

## Author

Built by Roberto Reyna ([rrobert8282](https://github.com/rrobert8282)) as a portfolio project, targeting eventual real-world use with a small service business in exchange for a live case study.
