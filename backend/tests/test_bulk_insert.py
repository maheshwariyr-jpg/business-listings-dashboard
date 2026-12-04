from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy.exc import DataError, IntegrityError, OperationalError
from sqlalchemy.orm import Session

from app import crud
from app.schemas import ListingCreate
from tests.conftest import make_listing


def post_bulk(client, listings):
    return client.post("/api/listings/bulk", json={"listings": listings})


def total_listings(client) -> int:
    return client.get("/api/listings").json()["total"]


def test_valid_insert_returns_real_statistics(client):
    response = post_bulk(client, [make_listing(), make_listing(business_name="Second")])

    assert response.status_code == 200
    assert response.json() == {"received": 2, "inserted": 2, "duplicates": 0}
    assert total_listings(client) == 2


def test_duplicates_are_skipped_within_and_across_requests(client):
    variant = make_listing(business_name="  AMBER   bakery ", phone=None)

    first = post_bulk(client, [make_listing(), variant])
    second = post_bulk(client, [make_listing(), make_listing(city="Delhi")])

    assert first.json() == {"received": 2, "inserted": 1, "duplicates": 1}
    assert second.json() == {"received": 2, "inserted": 1, "duplicates": 1}
    assert total_listings(client) == 2


def test_text_is_normalised_and_phone_stays_a_string(client):
    post_bulk(client, [make_listing(city="  new   delhi ", category="BAKERY", phone="  ")])

    item = client.get("/api/listings").json()["items"][0]
    assert (item["city"], item["category"], item["phone"]) == ("New Delhi", "Bakery", None)
    assert item["created_at"]


def test_title_casing_keeps_apostrophes_intact():
    listing = ListingCreate(**make_listing(category="men's wear"))

    assert listing.category == "Men's Wear"


def test_non_latin_text_round_trips(client):
    post_bulk(client, [make_listing(business_name="शर्मा मिठाई भंडार 🍬")])

    assert client.get("/api/listings").json()["items"][0]["business_name"] == (
        "शर्मा मिठाई भंडार 🍬"
    )


@pytest.mark.parametrize(
    "bad_listing",
    [
        {"business_name": "Only a name"},
        make_listing(business_name="   "),
        make_listing(city=None),
        make_listing(address="x" * 501),
        make_listing(phone="call me"),
        make_listing(phone="12"),
        make_listing(phone=9876543210),
        make_listing(unexpected="field"),
    ],
)
def test_one_invalid_record_rejects_the_whole_request(client, bad_listing):
    response = post_bulk(client, [make_listing(), bad_listing])

    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"][:3] == ["body", "listings", 1]
    assert total_listings(client) == 0


@pytest.mark.parametrize("body", [{}, {"listings": []}, [make_listing()]])
def test_empty_or_wrongly_shaped_requests_are_rejected(client, body):
    assert client.post("/api/listings/bulk", json=body).status_code == 422


def test_malformed_json_is_rejected(client):
    response = client.post(
        "/api/listings/bulk", content="{oops", headers={"Content-Type": "application/json"}
    )

    assert response.status_code == 422


def test_request_limits(client):
    too_many = post_bulk(client, [make_listing()] * 1001)
    too_large = client.post("/api/listings/bulk", content=b"x" * (2 * 1024 * 1024 + 1))

    assert too_many.status_code == 422
    assert too_large.status_code == 413


def stored_count(session_factory) -> int:
    with session_factory() as session:
        return session.query(crud.Listing).count()


def test_failure_part_way_through_rolls_back_everything(session_factory, monkeypatch):
    real_execute = Session.execute
    calls = []

    def fail_on_second_insert(session, statement, *args, **kwargs):
        calls.append(statement)
        if len(calls) == 2:
            raise OperationalError("INSERT", {}, Exception("connection lost"))
        return real_execute(session, statement, *args, **kwargs)

    listings = [ListingCreate(**make_listing(business_name=name)) for name in ("One", "Two")]
    with monkeypatch.context() as patch:
        patch.setattr(Session, "execute", fail_on_second_insert)
        with session_factory() as session, pytest.raises(OperationalError):
            crud.bulk_insert_listings(session, listings)

    assert stored_count(session_factory) == 0


@pytest.mark.parametrize(
    "changes, expected_error",
    [({"category": None}, IntegrityError), ({"city": "x" * 101}, DataError)],
)
def test_other_database_errors_are_not_counted_as_duplicates(
    session_factory, changes, expected_error
):
    # model_construct skips validation, so the database itself has to reject the row.
    bad_row = ListingCreate.model_construct(**make_listing(**changes))
    bad_row_listings = [ListingCreate(**make_listing(business_name="Good")), bad_row]

    with session_factory() as session, pytest.raises(expected_error):
        crud.bulk_insert_listings(session, bad_row_listings)

    assert stored_count(session_factory) == 0


def test_concurrent_imports_never_store_a_listing_twice(session_factory):
    listings = [ListingCreate(**make_listing(business_name=f"Shop {n}")) for n in range(100)]

    def run_import(_):
        with session_factory() as session:
            return crud.bulk_insert_listings(session, listings)

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(run_import, range(2)))

    assert sum(result.inserted for result in results) == 100
    assert sum(result.duplicates for result in results) == 100
    assert stored_count(session_factory) == 100


def test_deadlock_is_retried(session_factory, monkeypatch):
    real_insert = crud.insert_new_rows
    attempts = []

    def deadlock_once(db, rows):
        attempts.append(rows)
        if len(attempts) == 1:
            real_insert(db, rows)
            raise OperationalError("INSERT", {}, Exception(crud.MYSQL_DEADLOCK, "Deadlock"))
        return real_insert(db, rows)

    monkeypatch.setattr(crud, "insert_new_rows", deadlock_once)
    with session_factory() as session:
        result = crud.bulk_insert_listings(session, [ListingCreate(**make_listing())])

    assert (len(attempts), result.inserted, result.duplicates) == (2, 1, 0)
    assert stored_count(session_factory) == 1


def test_full_size_request(client):
    listings = [make_listing(business_name=f"Shop {n}") for n in range(1000)]

    assert post_bulk(client, listings).json() == {
        "received": 1000, "inserted": 1000, "duplicates": 0,
    }


@pytest.mark.parametrize("length", ["abc", "-5", "1.5"])
def test_malformed_content_length_is_a_client_error(client, length):
    response = client.post(
        "/api/listings/bulk", content=b"{}", headers={"Content-Length": length}
    )

    assert response.status_code == 400
