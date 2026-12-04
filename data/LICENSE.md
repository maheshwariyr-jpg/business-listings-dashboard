# Data licence and attribution

This licence notice covers the business data in this repository:

- `data/listings.csv`
- the rows in `database/business_listings_dump.sql`

Contains information from OpenStreetMap, which is made available under the
[Open Database Licence (ODbL) 1.0](https://opendatacommons.org/licenses/odbl/1-0/).

Data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright).

| | |
|---|---|
| Download source | [Geofabrik, India, Northern Zone](https://download.geofabrik.de/asia/india/northern-zone.html) (`northern-zone-latest.osm.pbf`) |
| Data timestamp | 2026-12-03T23:00:51Z |
| Method | Offline extraction with `backend/scripts/extract_pbf.py` |
| Records | 5,820 |

Changes made to the OpenStreetMap data: only named businesses with a category,
city and address were selected; tags were mapped to category names; addresses were
assembled from `addr:*` tags; missing city tags were filled from mapped city
boundaries; "Gurgaon" in city tags was written as "Gurugram"; text was cleaned of
extra whitespace and all-lower or all-upper case city and category names were
capitalised; only the first phone number was kept; duplicates were removed.

If you share these files, or a database derived from them, keep this notice and
follow the ODbL, including its attribution and share-alike conditions. This notice
is a summary; the licence text is authoritative.

The `osm_id` column identifies the source object. For example, `node/123` is at
`https://www.openstreetmap.org/node/123`.
