"""Extract business listings from a downloaded OpenStreetMap extract (.osm.pbf).

This works offline on a file such as Geofabrik's northern-zone-latest.osm.pbf.
OpenStreetMap data is available under the Open Database Licence (ODbL 1.0).
See data/LICENSE.md for the attribution that goes with the extracted records.

A record needs a name, a business category, a city and an address. The city comes
from the addr:city tag, or else from a mapped city or town boundary containing the
place. The address comes only from addr:* tags. Nothing is guessed.

Usage (from the backend folder):  python -m scripts.extract_pbf path\\to\\file.osm.pbf
"""

import argparse
import logging
from collections import Counter
from pathlib import Path

import osmium
import shapely

from app.schemas import ListingCreate, clean_text
from scripts.csv_io import DATA_DIR, write_listings
from scripts.scraper import (
    CATEGORY_NAMES,
    SOURCE_NAME,
    build_address,
    first_phone,
    validate_listing,
)

MINIMUM_LISTINGS = 500
BUSINESS_KEYS = ("amenity", "shop", "tourism", "leisure", "office")
# None means every value of the key counts, apart from the ignored ones.
BUSINESS_VALUES = {
    "amenity": {
        "restaurant", "cafe", "fast_food", "pharmacy", "bank", "clinic", "dentist",
        "hospital", "fuel",
    },
    "shop": None,
    "tourism": {"hotel", "guest_house"},
    "leisure": {"fitness_centre"},
    "office": {
        "accountant", "advertising_agency", "architect", "company", "consulting",
        "coworking", "employment_agency", "estate_agent", "financial", "insurance",
        "it", "lawyer", "logistics", "tax_advisor", "telecommunication", "travel_agent",
    },
}
IGNORED_VALUES = {"yes", "no", "vacant"}
OFFICE_NAMES = {
    "company": "Commercial Office",
    "it": "IT Office",
    "estate_agent": "Estate Agent",
    "travel_agent": "Travel Agent",
    "tax_advisor": "Tax Advisor",
    "accountant": "Accountant",
    "lawyer": "Law Office",
}
ADDRESS_KEYS_REQUIRED = ("addr:street", "addr:place", "addr:suburb", "addr:neighbourhood")
# Delhi and Chandigarh are mapped as state-level territories rather than city areas.
CITY_TERRITORIES = {"Delhi", "Chandigarh"}
# Official renamings, so that one city is not counted twice.
CITY_ALIASES = {"gurgaon": "Gurugram"}

logger = logging.getLogger("extract_pbf")


def get_category(tags: dict) -> str | None:
    for key, allowed in BUSINESS_VALUES.items():
        value = tags.get(key, "").split(";")[0].strip()
        if not value or value in IGNORED_VALUES or (allowed is not None and value not in allowed):
            continue
        if key == "office":
            return OFFICE_NAMES.get(value, f"{value.replace('_', ' ').title()} Office")
        return CATEGORY_NAMES.get(value, value.replace("_", " ").title())
    return None


def boundary_city_name(tags: dict) -> str | None:
    """Return the city name if these tags describe the boundary of a city or town."""
    name = tags.get("name:en") or tags.get("name")
    if tags.get("place") in ("city", "town"):
        return name
    is_territory = tags.get("boundary") == "administrative" and tags.get("admin_level") == "4"
    return name if is_territory and name in CITY_TERRITORIES else None


def tagged_city(tags: dict) -> str | None:
    """Return addr:city when it looks like a city name rather than a whole address."""
    city = clean_text(tags.get("addr:city", ""))
    if not city or "," in city or any(character.isdigit() for character in city):
        return None
    return CITY_ALIASES.get(city.casefold(), city)


def read_file(path: Path) -> tuple[list[tuple], list[tuple], Counter]:
    """Read the file once, returning candidate businesses and city boundaries."""
    businesses: list[tuple[str, dict, shapely.Point]] = []
    boundaries: list[tuple[str, shapely.Geometry]] = []
    statistics: Counter = Counter()
    geometry_factory = osmium.geom.WKBFactory()
    wanted = osmium.filter.KeyFilter(*BUSINESS_KEYS, "place", "boundary")
    processor = osmium.FileProcessor(str(path)).with_areas(wanted).with_filter(wanted)

    for element in processor:
        # Closed ways and multipolygon relations arrive a second time as areas,
        # so only nodes and areas are used.
        if not (element.is_node() or element.is_area()):
            continue
        tags = dict(element.tags)
        city_name = boundary_city_name(tags) if element.is_area() else None
        is_business = get_category(tags) is not None
        if not (city_name or is_business):
            continue
        try:
            if element.is_area():
                shape = shapely.from_wkb(geometry_factory.create_multipolygon(element))
                kind = "way" if element.from_way() else "relation"
                osm_id = f"{kind}/{element.orig_id()}"
            else:
                shape = shapely.Point(element.location.lon, element.location.lat)
                osm_id = f"node/{element.id}"
        except (RuntimeError, osmium.InvalidLocationError):
            statistics["broken_geometry"] += 1
            continue
        if city_name:
            boundaries.append((city_name, shape))
        if is_business:
            businesses.append((osm_id, tags, shape.representative_point()))
    return businesses, boundaries, statistics


def extract(path: Path) -> tuple[list[ListingCreate], list[str], Counter]:
    """Return unique valid listings, their OpenStreetMap ids and what happened to the rest."""
    businesses, boundaries, statistics = read_file(path)
    statistics["city_boundaries"] = len(boundaries)
    tree = shapely.STRtree([shape for _, shape in boundaries])
    listings: dict[str, tuple[ListingCreate, str]] = {}

    for osm_id, tags, point in sorted(businesses, key=lambda business: business[0]):
        statistics["business_elements"] += 1
        city = tagged_city(tags)
        from_boundary = city is None
        if from_boundary:
            matches = [boundaries[index] for index in tree.query(point, predicate="intersects")]
            # The smallest containing area is the most specific one.
            if matches:
                city = min(matches, key=lambda match: match[1].area)[0]
        if not tags.get("name"):
            statistics["skipped_no_name"] += 1
            continue
        if not city:
            statistics["skipped_no_city"] += 1
            continue
        address = build_address(tags, city, ADDRESS_KEYS_REQUIRED)
        if not address:
            statistics["skipped_no_address"] += 1
            continue
        listing = validate_listing(
            {
                "business_name": tags["name"],
                "category": get_category(tags),
                "city": city,
                "address": address,
                "phone": first_phone(tags),
                "source": SOURCE_NAME,
            }
        )
        if listing is None:
            statistics["skipped_invalid"] += 1
        elif listing.dedupe_key() in listings:
            statistics["duplicates"] += 1
        else:
            listings[listing.dedupe_key()] = (listing, osm_id)
            statistics["city_from_boundary"] += from_boundary
            statistics["with_phone"] += listing.phone is not None

    statistics["valid_unique"] = len(listings)
    return (
        [listing for listing, _ in listings.values()],
        [osm_id for _, osm_id in listings.values()],
        statistics,
    )


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description="Extract listings from an .osm.pbf file.")
    parser.add_argument("path", type=Path, help="downloaded OpenStreetMap extract")
    parser.add_argument("--output", type=Path, default=DATA_DIR / "osm_listings.csv")
    args = parser.parse_args()
    if not args.path.is_file():
        parser.error(f"file not found: {args.path}")

    header = osmium.FileProcessor(str(args.path)).header
    logger.info("Data timestamp: %s", header.get("osmosis_replication_timestamp") or "unknown")
    logger.info("Reading %s. A large extract can take a while.", args.path.name)
    listings, osm_ids, statistics = extract(args.path)
    logger.info("Extraction statistics: %s", dict(statistics))
    if not listings:
        raise SystemExit("No listings found; no file written.")
    write_listings(args.output, listings, osm_ids)
    logger.info("Wrote %d listings to %s", len(listings), args.output)
    if len(listings) < MINIMUM_LISTINGS:
        logger.warning("Fewer than %d listings: keep the current dataset.", MINIMUM_LISTINGS)


if __name__ == "__main__":
    main()
