"""Generate fictional listings for development and demonstration.

Nothing produced here describes a real business. Phone numbers begin with 00000,
which is not a dialable Indian number, and the source is "Synthetic Sample".

Usage (from the backend folder):  python -m scripts.generate_sample_data

Writes data/sample_listings.csv, so the real dataset in data/listings.csv is not touched.
"""

import argparse
import itertools
import random
from pathlib import Path

from app.schemas import ListingCreate
from scripts.csv_io import DATA_DIR, write_listings

SYNTHETIC_SOURCE = "Synthetic Sample"
MISSING_PHONE_RATE = 0.12

# City and category weights are uneven so that the reports are worth comparing.
CITY_WEIGHTS = {
    "Ahmedabad": 12, "Bengaluru": 14, "Chandigarh": 7, "Chennai": 10,
    "Delhi": 15, "Hyderabad": 11, "Jaipur": 7, "Kolkata": 9,
    "Lucknow": 6, "Mumbai": 16, "Pune": 9, "Surat": 6,
}
# category -> (weight, endings used in business names)
CATEGORIES = {
    "Restaurant": (16, ["Kitchen", "Dining Hall", "Eatery"]),
    "Grocery Store": (14, ["Provision Store", "Mart", "Grocers"]),
    "Clothing Store": (11, ["Garments", "Apparel", "Fashions"]),
    "Salon": (9, ["Salon", "Style Studio"]),
    "Pharmacy": (9, ["Medicals", "Pharmacy"]),
    "Electronics Store": (8, ["Electronics", "Digital World"]),
    "Bakery": (7, ["Bakery", "Bake House"]),
    "Hardware Store": (6, ["Hardware", "Tools and Paints"]),
    "Clinic": (6, ["Clinic", "Health Centre"]),
    "Fitness Centre": (5, ["Fitness", "Gym"]),
    "Coaching Institute": (5, ["Academy", "Classes"]),
    "Automobile Service": (4, ["Auto Works", "Motor Care"]),
}
NAME_FIRST = [
    "Amber", "Blue", "Cedar", "Coral", "Crescent", "Golden", "Green", "Indigo",
    "Ivory", "Jade", "Lotus", "Maple", "Orchid", "Saffron", "Silver", "Teak",
]
NAME_SECOND = [
    "Arch", "Bridge", "Courtyard", "Field", "Grove", "Harbour", "Lantern",
    "Meadow", "Peak", "River", "Square", "Terrace",
]
LOCALITIES = ["Demo Nagar", "Sample Colony", "Example Enclave", "Placeholder Park", "Test Vihar"]
ROADS = ["Station Road", "Market Road", "Ring Road", "Temple Street", "College Road"]


def generate_listings(count: int, seed: int = 42) -> list[ListingCreate]:
    """Return `count` unique fictional listings. The same seed gives the same data."""
    randomizer = random.Random(seed)
    name_pairs = list(itertools.product(NAME_FIRST, NAME_SECOND))
    used_names: set[tuple[str, str]] = set()
    listings = []

    while len(listings) < count:
        city = randomizer.choices(list(CITY_WEIGHTS), weights=CITY_WEIGHTS.values())[0]
        category = randomizer.choices(
            list(CATEGORIES), weights=[weight for weight, _ in CATEGORIES.values()]
        )[0]
        first, second = randomizer.choice(name_pairs)
        name = f"{first} {second} {randomizer.choice(CATEGORIES[category][1])}"
        if (name, city) in used_names:
            continue
        used_names.add((name, city))

        phone = None
        if randomizer.random() >= MISSING_PHONE_RATE:
            phone = f"+91 00000 {randomizer.randrange(100_000):05d}"
        address = (
            f"Shop {randomizer.randint(1, 240)}, {randomizer.choice(ROADS)}, "
            f"{randomizer.choice(LOCALITIES)}, {city}"
        )
        listings.append(
            ListingCreate(
                business_name=name,
                category=category,
                city=city,
                address=address,
                phone=phone,
                source=SYNTHETIC_SOURCE,
            )
        )
    return listings


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate fictional business listings.")
    parser.add_argument("--count", type=int, default=650)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output", type=Path, default=DATA_DIR / "sample_listings.csv")
    args = parser.parse_args()
    if not 1 <= args.count <= 20_000:
        parser.error("--count must be between 1 and 20000")

    write_listings(args.output, generate_listings(args.count, args.seed))
    print(f"Wrote {args.count} synthetic listings to {args.output}")


if __name__ == "__main__":
    main()
