"""Load a listings CSV into MySQL. Safe to run repeatedly: duplicates are skipped.

Unlike the bulk API, invalid CSV rows are logged and skipped one by one.

Usage (from the backend folder):  python -m scripts.import_listings [path.csv]
"""

import argparse
import logging
from pathlib import Path

from pydantic import ValidationError

from app.crud import bulk_insert_listings
from app.database import SessionLocal
from app.schemas import ListingCreate
from scripts.csv_io import DATA_DIR, OSM_ID_FIELD, read_rows

logger = logging.getLogger("import_listings")


def validate_rows(rows: list[dict]) -> list[ListingCreate]:
    listings = []
    # Row 1 of the file is the header, so data starts on line 2.
    for line_number, row in enumerate(rows, start=2):
        fields = {key: value for key, value in row.items() if key != OSM_ID_FIELD}
        try:
            listings.append(ListingCreate.model_validate(fields))
        except ValidationError as error:
            fields = ", ".join(str(item["loc"][0]) for item in error.errors())
            logger.warning("Skipped line %d: invalid %s", line_number, fields)
    return listings


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description="Import a listings CSV into MySQL.")
    parser.add_argument("path", type=Path, nargs="?", default=DATA_DIR / "listings.csv")
    args = parser.parse_args()

    rows = read_rows(args.path)
    listings = validate_rows(rows)
    if not listings:
        raise SystemExit("No valid listings found; nothing imported.")

    with SessionLocal() as session:
        result = bulk_insert_listings(session, listings)
    logger.info(
        "Rows read: %d | invalid: %d | inserted: %d | duplicates: %d",
        len(rows),
        len(rows) - len(listings),
        result.inserted,
        result.duplicates,
    )


if __name__ == "__main__":
    main()
