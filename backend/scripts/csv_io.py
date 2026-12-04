import csv
from pathlib import Path

from app.schemas import ListingCreate

DATA_DIR = Path(__file__).resolve().parents[2] / "data"
CSV_FIELDS = list(ListingCreate.model_fields)


# Traceability column written by the OpenStreetMap extractor; it is not stored in MySQL.
OSM_ID_FIELD = "osm_id"


def write_listings(
    path: Path, listings: list[ListingCreate], osm_ids: list[str] | None = None
) -> None:
    rows = [listing.model_dump() for listing in listings]
    fields = CSV_FIELDS
    if osm_ids is not None:
        fields = [*CSV_FIELDS, OSM_ID_FIELD]
        rows = [{**row, OSM_ID_FIELD: osm_id} for row, osm_id in zip(rows, osm_ids, strict=True)]
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def read_rows(path: Path) -> list[dict[str, str]]:
    # utf-8-sig also accepts files re-saved by Excel with a byte order mark.
    with path.open(newline="", encoding="utf-8-sig") as file:
        return list(csv.DictReader(file))
