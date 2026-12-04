import re

import pytest
import requests

from scripts import scraper
from scripts.csv_io import DATA_DIR, OSM_ID_FIELD, read_rows, write_listings
from scripts.generate_sample_data import SYNTHETIC_SOURCE, generate_listings
from scripts.import_listings import validate_rows


def element(**tags) -> dict:
    defaults = {"name": "Corner Shop", "shop": "convenience", "addr:street": "MG Road"}
    return {"tags": {**defaults, **tags}}


def test_generator_is_reproducible_unique_and_labelled():
    listings = generate_listings(650)

    assert listings == generate_listings(650)
    assert len({listing.dedupe_key() for listing in listings}) == 650
    assert {listing.source for listing in listings} == {SYNTHETIC_SOURCE}
    assert any(listing.phone is None for listing in listings)
    assert all(listing.phone.startswith("+91 00000") for listing in listings if listing.phone)
    assert len({listing.city for listing in listings}) >= 10


def test_csv_round_trip_and_invalid_rows_are_skipped(tmp_path):
    path = tmp_path / "listings.csv"
    write_listings(path, generate_listings(5))
    rows = read_rows(path)
    rows.append({**rows[0], "business_name": ""})

    assert len(validate_rows(rows)) == 5


def test_shipped_dataset_is_valid_unique_and_traceable():
    rows = read_rows(DATA_DIR / "listings.csv")
    listings = validate_rows(rows)

    assert len(listings) == len(rows) >= 500
    assert len({listing.dedupe_key() for listing in listings}) == len(rows)
    assert {listing.source for listing in listings} == {scraper.SOURCE_NAME}
    assert len({row[OSM_ID_FIELD] for row in rows}) == len(rows)
    assert all(re.fullmatch(r"(node|way|relation)/\d+", row[OSM_ID_FIELD]) for row in rows)


def test_parse_element_maps_tags_without_inventing_values():
    listing = scraper.parse_element(element(**{"addr:housenumber": "12"}), "Pune")

    assert listing.category == "Grocery Store"
    assert listing.address == "12, MG Road, Pune"
    assert listing.phone is None
    assert listing.source == "OpenStreetMap"


def test_parse_element_phone_handling():
    several = scraper.parse_element(element(phone="+91 20 1234 5678;+91 99"), "Pune")
    unusable = scraper.parse_element(element(phone="ask at counter"), "Pune")

    assert several.phone == "+91 20 1234 5678"
    assert unusable is not None and unusable.phone is None


def test_parse_element_requires_name_address_and_category():
    assert scraper.parse_element(element(name=""), "Pune") is None
    assert scraper.parse_element(element(**{"addr:street": ""}), "Pune") is None
    assert scraper.parse_element(element(shop="unknown"), "Pune") is None


class FakeResponse:
    def __init__(self, status_code=200, payload=None):
        self.status_code = status_code
        self.payload = payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}")

    def json(self):
        return self.payload


class FakeSession:
    def __init__(self, *responses):
        self.responses = list(responses)
        self.calls = 0

    def post(self, url, data, timeout):
        assert timeout
        self.calls += 1
        return self.responses.pop(0)


def test_fetch_retries_temporary_errors(monkeypatch):
    monkeypatch.setattr(scraper.time, "sleep", lambda seconds: None)
    session = FakeSession(FakeResponse(429), FakeResponse(payload={"elements": [element()]}))

    assert scraper.fetch_elements(session, "Pune") == [element()]
    assert session.calls == 2


@pytest.mark.parametrize("status", scraper.REFUSED_STATUSES)
def test_fetch_does_not_retry_refused_access(status):
    session = FakeSession(FakeResponse(status))

    assert scraper.fetch_elements(session, "Pune") == []
    assert session.calls == 1


def test_collect_counts_invalid_and_duplicate_records(monkeypatch):
    monkeypatch.setattr(
        scraper, "fetch_elements", lambda session, city: [element(), element(), element(name="")]
    )

    listings, statistics = scraper.collect(["Pune"])

    assert len(listings) == 1
    assert (statistics["fetched"], statistics["duplicates"], statistics["invalid"]) == (3, 1, 1)
