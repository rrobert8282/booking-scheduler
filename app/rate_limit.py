"""In-memory request limits. Counts are per process, which fits the single instance this runs on;
give `limits` a Redis storage before running more than one."""
from fastapi import HTTPException, Request
from limits import RateLimitItem, parse
from limits.storage import MemoryStorage
from limits.strategies import MovingWindowRateLimiter

limiter = MovingWindowRateLimiter(MemoryStorage())

SIGNUPS_PER_IP = parse("5/hour")
LOGINS_PER_IP = parse("10/minute")
FAILED_LOGINS_PER_ACCOUNT = parse("20/15 minutes")
BOOKINGS_PER_IP = parse("10/hour")
BOOKINGS_PER_BUSINESS = parse("100/hour")


def too_many_requests(limit: RateLimitItem) -> HTTPException:
    return HTTPException(
        status_code=429,
        detail="Too many requests, try again later",
        headers={"Retry-After": str(limit.get_expiry())},
    )


def count(limit: RateLimitItem, *key: str) -> None:
    if not limiter.hit(limit, *key):
        raise too_many_requests(limit)


def client_ip(request: Request) -> str:
    # Cloudflare, in front of Render, sets this header and rejects requests that bring their own.
    return request.headers.get("cf-connecting-ip") or request.client.host


def limit_signups(request: Request) -> None:
    count(SIGNUPS_PER_IP, "signup", client_ip(request))


def limit_logins(request: Request) -> None:
    count(LOGINS_PER_IP, "login", client_ip(request))


def limit_bookings(request: Request) -> None:
    count(BOOKINGS_PER_IP, "booking", client_ip(request))


def limit_business_bookings(business_id: int) -> None:
    count(BOOKINGS_PER_BUSINESS, "business-booking", str(business_id))


def check_failed_logins(email: str) -> None:
    if not limiter.test(FAILED_LOGINS_PER_ACCOUNT, "failed-login", email):
        raise too_many_requests(FAILED_LOGINS_PER_ACCOUNT)


def record_failed_login(email: str) -> None:
    limiter.hit(FAILED_LOGINS_PER_ACCOUNT, "failed-login", email)
