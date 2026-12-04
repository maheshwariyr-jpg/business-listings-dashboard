"""Collect Indian business listings from OpenStreetMap through the Overpass API.

OpenStreetMap data is free to reuse under the Open Database Licence (ODbL) with
attribution. One request is made per city, with a pause between requests.
Only records that already have a name and a street-level address are kept, and a
missing phone number stays empty. Nothing is invented.

The default server is Private.coffee, whose terms allow use by any project. The main
overpass-api.de server is not used: its policy discourages applications like this one.

Usage (from the backend folder):  python -m scripts.scraper
"""

import argparse
import logging
import time
from collections import Counter
from pathlib import Path

import requests
from pydantic import ValidationError

from app.schemas import ListingCreate, clean_text
from scripts.csv_io import DATA_DIR, write_listings

OVERPASS_URL = "https://overpass.private.coffee/api/interpreter"
USER_AGENT = "business-listings-dashboard/1.0 (student assignment)"
SOURCE_NAME = "OpenStreetMap"
REQUEST_TIMEOUT_SECONDS = 120
PAUSE_SECONDS = 10
RETRY_PAUSE_SECONDS = 30
MAX_ATTEMPTS = 3
REFUSED_STATUSES = (401, 403, 406)

# city -> bounding box (south, west, north, east)
CITIES = {
    "Ahmedabad": (22.92, 72.46, 23.14, 72.70),
    "Bengaluru": (12.83, 77.46, 13.14, 77.78),
    "Chandigarh": (30.66, 76.69, 30.80, 76.85),
    "Chennai": (12.90, 80.12, 13.23, 80.31),
    "Delhi": (28.50, 77.05, 28.75, 77.34),
    "Hyderabad": (17.30, 78.30, 17.55, 78.60),
    "Jaipur": (26.78, 75.68, 27.02, 75.92),
    "Kolkata": (22.45, 88.27, 22.66, 88.45),
    "Mumbai": (18.89, 72.77, 19.28, 72.99),
    "Pune": (18.42, 73.74, 18.64, 73.98),
}
# Tag values collected from each OpenStreetMap key, and any friendlier category names.
OSM_TAGS = {
    "amenity": "restaurant|cafe|fast_food|pharmacy|bank|clinic|dentist|hospital|fuel",
    "shop": "supermarket|convenience|clothes|bakery|electronics|hardware|hairdresser|"
    "beauty|jewelry|furniture|mobile_phone|car_repair|books|shoes|optician",
    "tourism": "hotel|guest_house",
    "leisure": "fitness_centre",
}
CATEGORY_NAMES = {
    "cafe": "Cafe",
    "fast_food": "Fast Food",
    "fuel": "Fuel Station",
    "supermarket": "Grocery Store",
    "convenience": "Grocery Store",
    "clothes": "Clothing Store",
    "electronics": "Electronics Store",
    "hardware": "Hardware Store",
    "hairdresser": "Salon",
    "beauty": "Salon",
    "jewelry": "Jewellery Store",
    "furniture": "Furniture Store",
    "mobile_phone": "Mobile Phone Store",
    "car_repair": "Automobile Service",
    "books": "Book Store",
    "shoes": "Footwear Store",
}
ADDRESS_KEYS = [
    "addr:housenumber", "addr:housename", "addr:street", "addr:place",
    "addr:suburb", "addr:neighbourhood", "addr:postcode",
]

logger = logging.getLogger("scraper")


def build_query(bounding_box: tuple[float, float, float, float]) -> str:
    box = ",".join(str(value) for value in bounding_box)
    # Asking only for places with an address keeps the response small.
    clauses = "".join(
        f'nwr["name"]["{key}"~"^({values})$"][~"^addr:(street|place|full)$"~"."]({box});'
        for key, values in OSM_TAGS.items()
    )
    return f"[out:json][timeout:90];({clauses});out tags;"


def fetch_elements(session: requests.Session, city: str) -> list[dict]:
    """Request one city, retrying temporary failures with a longer pause each time."""
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            response = session.post(
                OVERPASS_URL,
                data={"data": build_query(CITIES[city])},
                timeout=REQUEST_TIMEOUT_SECONDS,
            )
            # Access refusals will not fix themselves, so do not keep asking.
            if response.status_code in REFUSED_STATUSES:
                logger.error("%s: access refused (HTTP %d)", city, response.status_code)
                return []
            response.raise_for_status()
            payload = response.json()
            if "remark" in payload:
                raise ValueError(f"incomplete result: {payload['remark']}")
            return payload["elements"]
        except (requests.RequestException, ValueError, KeyError) as error:
            logger.warning("%s: attempt %d failed: %s", city, attempt, error)
            if attempt < MAX_ATTEMPTS:
                time.sleep(RETRY_PAUSE_SECONDS * attempt)
    return []


def build_address(
    tags: dict, city: str, required_keys: tuple[str, ...] = ("addr:street", "addr:place")
) -> str | None:
    """Join the tagged address parts. Return None unless one of required_keys is present."""
    if tags.get("addr:full"):
        return clean_text(tags["addr:full"])
    if not any(tags.get(key) for key in required_keys):
        return None
    parts = [clean_text(tags[key]) for key in ADDRESS_KEYS if tags.get(key)]
    return ", ".join([*parts, city])


def get_category(tags: dict) -> str | None:
    for key, values in OSM_TAGS.items():
        value = tags.get(key)
        if value in values.split("|"):
            return CATEGORY_NAMES.get(value, value.replace("_", " ").title())
    return None


def first_phone(tags: dict) -> str:
    """Return the first published business number, or an empty string."""
    phone = tags.get("phone") or tags.get("contact:phone") or tags.get("contact:mobile") or ""
    # OpenStreetMap separates multiple phone numbers with semicolons.
    return phone.split(";")[0].strip()


def validate_listing(fields: dict) -> ListingCreate | None:
    """Validate a collected record, dropping only the phone if that alone is unusable."""
    try:
        return ListingCreate(**fields)
    except ValidationError as error:
        if any(item["loc"] != ("phone",) for item in error.errors()):
            return None
        return ListingCreate(**{**fields, "phone": None})


def parse_element(element: dict, city: str) -> ListingCreate | None:
    """Convert one Overpass element, or return None if required data is missing."""
    tags = element.get("tags", {})
    return validate_listing(
        {
            "business_name": tags.get("name"),
            "category": get_category(tags),
            "city": city,
            "address": build_address(tags, city),
            "phone": first_phone(tags),
            "source": SOURCE_NAME,
        }
    )


def collect(cities: list[str]) -> tuple[list[ListingCreate], Counter]:
    """Collect unique valid listings and count what happened to every element."""
    listings: dict[str, ListingCreate] = {}
    statistics: Counter = Counter()
    with requests.Session() as session:
        session.headers["User-Agent"] = USER_AGENT
        for position, city in enumerate(cities):
            if position:
                time.sleep(PAUSE_SECONDS)
            elements = fetch_elements(session, city)
            if not elements:
                statistics["cities_without_data"] += 1
            for element in elements:
                statistics["fetched"] += 1
                listing = parse_element(element, city)
                if listing is None:
                    statistics["invalid"] += 1
                elif listing.dedupe_key() in listings:
                    statistics["duplicates"] += 1
                else:
                    listings[listing.dedupe_key()] = listing
            logger.info("%s: %d elements received", city, len(elements))
    statistics["valid_unique"] = len(listings)
    return list(listings.values()), statistics


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description="Collect listings from OpenStreetMap.")
    parser.add_argument("--cities", nargs="+", choices=sorted(CITIES), default=list(CITIES))
    parser.add_argument("--output", type=Path, default=DATA_DIR / "osm_listings.csv")
    args = parser.parse_args()

    listings, statistics = collect(args.cities)
    logger.info("Collection statistics: %s", dict(statistics))
    if not listings:
        raise SystemExit("No listings collected; no file written.")
    write_listings(args.output, listings)
    logger.info("Wrote %d listings to %s", len(listings), args.output)


if __name__ == "__main__":
    main()
