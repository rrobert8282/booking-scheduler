from datetime import timedelta

import pytest

from tests.conftest import START


@pytest.fixture
def bookings(client, business, book):
    """Two confirmed bookings on the first day, one cancelled on the next."""
    book(business, START + timedelta(hours=2))
    book(business, START)
    cancelled = book(business, START + timedelta(days=1)).json()
    client.patch(f"/bookings/{cancelled['id']}/cancel", headers=business.auth)


@pytest.fixture
def list_bookings(client, business):
    def get(**params):
        return client.get("/bookings", params=params, headers=business.auth)

    return get


def test_earliest_first_with_names(bookings, list_bookings):
    items = list_bookings().json()
    assert [item["start_at"][:16] for item in items] == [
        "2030-03-04T15:00",
        "2030-03-04T17:00",
        "2030-03-05T15:00",
    ]
    assert items[0]["staff_name"] == "salon staff"
    assert items[0]["service_name"] == "Haircut"


def test_never_shows_another_business(client, bookings, make_business, book):
    other = make_business("other")
    book(other)
    [item] = client.get("/bookings", headers=other.auth).json()
    assert item["business_id"] == other.id


@pytest.mark.parametrize(
    "params, count",
    [
        ({"start_from": (START + timedelta(hours=1)).isoformat()}, 2),
        ({"start_from": START.isoformat()}, 3),
        ({"start_before": "2030-03-05T00:00:00"}, 2),  # no timezone means UTC
        ({"status": "cancelled"}, 1),
        ({"limit": 1}, 1),
    ],
)
def test_filters(bookings, list_bookings, params, count):
    assert len(list_bookings(**params).json()) == count


@pytest.mark.parametrize("limit", [0, -1, 501])
def test_limit_bounds(list_bookings, limit):
    assert list_bookings(limit=limit).status_code == 422
