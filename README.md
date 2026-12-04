# Business Listings Dashboard

A dashboard for importing, browsing and reporting on business listings. A FastAPI
service stores the listings in MySQL, and a React page shows summary counts, three
reports and a searchable, filterable table.

It ships with **5,820 business listings from OpenStreetMap** for northern India,
obtained by offline extraction from a downloaded regional file, not by live web
scraping. See [Data](#data).

## Technology stack

- Backend: Python, FastAPI, Pydantic, SQLAlchemy, PyMySQL
- Database: MySQL 8
- Frontend: React, Vite, JavaScript, Recharts, plain CSS
- Data collection: Requests (Overpass API), pyosmium and Shapely (offline extract)
- Tests: Pytest

## Project structure

```
backend/
  app/            config, database, models, schemas, crud, routers
  scripts/        web collector, offline extractor, sample data generator, CSV importer
  tests/          API and script tests
database/         schema.sql and business_listings_dump.sql
data/             listings.csv and its licence notice (LICENSE.md)
frontend/src/     React components and API client
```

## Prerequisites

- Python 3.11 or newer
- Node.js 20.19+ or 22.12+
- MySQL Server 8.0 or newer, running locally

The commands below are for Windows PowerShell and start from the project folder.
If `mysql` is not recognised, add MySQL's `bin` folder to PATH for the session
(adjust the version number if needed):

```powershell
$env:Path += ";C:\Program Files\MySQL\MySQL Server 8.0\bin"
```

## 1. MySQL setup

Import the dump. It creates the `business_listings` database, the
`listing_master` table and the 5,820 records. **It drops and recreates
`listing_master` if that table already exists.**

```powershell
mysql -u root -p --default-character-set=utf8mb4 -e "source database/business_listings_dump.sql"
```

Create a user for the application. Open a MySQL prompt with `mysql -u root -p`,
then run the following with a password of your own:

```sql
CREATE USER 'listings_user'@'localhost' IDENTIFIED BY 'choose-a-password';
GRANT ALL PRIVILEGES ON business_listings.* TO 'listings_user'@'localhost';
CREATE DATABASE business_listings_test CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
GRANT ALL PRIVILEGES ON business_listings_test.* TO 'listings_user'@'localhost';
```

The `_test` database is used only by the automated tests.

To start with an empty table instead of the dump, run
`mysql -u root -p -e "source database/schema.sql"`, then import the CSV after
step 3 with `python -m scripts.import_listings`.

## 2. Environment variables

```powershell
Copy-Item backend\.env.example backend\.env
Copy-Item frontend\.env.example frontend\.env
```

Edit `backend\.env` and set `DB_PASSWORD`.

| Variable | File | Purpose |
|---|---|---|
| `DB_HOST`, `DB_PORT` | backend | MySQL address |
| `DB_USER`, `DB_PASSWORD` | backend | MySQL credentials (required) |
| `DB_NAME` | backend | Application database |
| `TEST_DB_NAME` | backend | Test database; must end in `_test` |
| `CORS_ORIGINS` | backend | Comma-separated origins allowed to call the API |
| `VITE_API_URL` | frontend | Base URL of the API |

## 3. Backend

```powershell
cd backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --port 8000
```

If PowerShell blocks the activation script, run
`Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` first.

- API documentation (Swagger): http://127.0.0.1:8000/docs
- Health check: http://127.0.0.1:8000/api/health

## 4. Frontend

In a second terminal:

```powershell
cd frontend
npm ci
npm run dev
```

Open http://localhost:5173.

Production build and local preview (the preview runs on port 4173, so add
`http://localhost:4173` to `CORS_ORIGINS` and restart the backend):

```powershell
npm run build
npm run preview
```

## API reference

| Method | Path | Description |
|---|---|---|
| GET | `/api/health` | Service and database status; 503 if MySQL is unreachable |
| POST | `/api/listings/bulk` | Insert 1 to 1000 listings |
| GET | `/api/listings` | Paginated listings |
| GET | `/api/dashboard/summary` | Total listings and distinct cities, categories, sources |
| GET | `/api/dashboard/cities` | Count per city |
| GET | `/api/dashboard/categories` | Count per category |
| GET | `/api/dashboard/sources` | Count per source |
| GET | `/api/dashboard/filters` | All cities, categories and sources for dropdowns |

`/api/listings` and the summary and report endpoints accept `city`, `category`
and `source`. `/api/listings` also accepts:

| Parameter | Default | Allowed |
|---|---|---|
| `search` | none | Part of a business name, up to 255 characters |
| `page` | 1 | 1 to 100000 |
| `page_size` | 20 | 1 to 100 |
| `sort_by` | `business_name` | `business_name`, `category`, `city`, `created_at` |
| `sort_order` | `asc` | `asc`, `desc` |

Bulk insert request and response:

```json
{
  "listings": [
    {
      "business_name": "Example Bakery",
      "category": "Bakery",
      "city": "Pune",
      "address": "Shop 1, Station Road",
      "phone": null,
      "source": "Manual Entry"
    }
  ]
}
```

```json
{ "received": 1, "inserted": 1, "duplicates": 0 }
```

All fields except `phone` are required. A phone number is a string with 6 to 15
digits. **One invalid record rejects the whole request** with status 422, and the
error shows its position. Valid duplicates are skipped and counted. The insert runs
in one transaction: any database error other than a duplicate listing stores
nothing. Other errors: 400 (malformed `Content-Length`), 411 (no `Content-Length`),
413 (body over 2 MB), 503 (database unavailable), 500 (other database error).

The CSV importer differs on purpose: it logs and skips invalid rows individually
and imports the rest.

## Data

### What is in this repository

`data/listings.csv` and the SQL dump contain the same **5,820 listings** from
OpenStreetMap (source `OpenStreetMap`).

| | |
|---|---|
| Collection method | Offline extraction from a downloaded file (no live scraping) |
| Input file | Geofabrik `northern-zone-latest.osm.pbf` |
| Data timestamp | 2026-12-03T23:00:51Z |
| Valid unique listings | 5,820 |
| Duplicates removed during extraction | 16 |
| With a phone number | 2,158 (37%) |
| Without a phone number | 3,662 (63%) |
| Cities | 497 (503 spellings; MySQL ignores letter case) |
| Categories | 174, of which 51 have a single listing |
| OpenStreetMap objects | 5,135 nodes, 677 ways, 8 relations |

The extraction was run on Windows. The CSV was then validated record by record
against the same rules as the API (no invalid or duplicate rows), imported into
MySQL, and compared row by row with the dump.

The CSV's last column, `osm_id` (for example `node/123`), traces each record to its
OpenStreetMap object. The importer reads the file but does not store that column.

### Data quality

The records are volunteer-mapped and are stored as extracted. They have not been
checked against the businesses themselves, so some may be outdated or wrong.

- City names are not standardised. "Delhi" and "New Delhi" are separate, and there
  are variants such as "Dharamsala" / "Dharamshala" and typos such as "Gurgram".
- 5 records give the city in Hindi, Punjabi or Urdu script.
- 20 records have a state, territory or country in the city field (for example
  "Punjab" or "India").
- A few records are plainly mis-tagged: one city is "Tempe", one is "Lahore", and
  one business name is a pair of coordinates.
- Similar categories can appear separately ("Travel Agency" / "Travel Agent",
  "Grocery Store" / "Grocery").
- Phone formats vary and some numbers look incomplete.
- The data covers only places that have a name and a mapped address, so counts do
  not measure how many businesses a city has.

### Licence and attribution

Data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright),
available under the
[Open Database Licence (ODbL) 1.0](https://opendatacommons.org/licenses/odbl/1-0/).
Keep [data/LICENSE.md](data/LICENSE.md) with any copy of the CSV or dump. The
dashboard shows the attribution in its footer. This licence applies to the data.

### Reproducing the extraction

`scripts/extract_pbf.py` reads a regional OpenStreetMap extract from disk, with no
API requests.

1. Open https://download.geofabrik.de/asia/india/northern-zone.html and download
   `northern-zone-latest.osm.pbf` once (about 215 MB). Do not commit it;
   `.gitignore` excludes `*.osm.pbf`.
2. Run the extractor from `backend` (MySQL is not needed for this step):

```powershell
python -m scripts.extract_pbf "$HOME\Downloads\northern-zone-latest.osm.pbf"
```

It writes `data/osm_listings.csv` and logs the data timestamp and statistics.
Geofabrik updates the file regularly, so a newer download gives different counts.

How a record is built:

- Categories come from `amenity`, `shop`, `office`, `tourism` and `leisure` tags.
- City is the `addr:city` tag, or else a mapped city or town boundary containing
  the place (Delhi and Chandigarh use their territory boundaries). Places with
  neither are skipped.
- Address comes from `addr:*` tags and needs a full address, street, place, suburb
  or neighbourhood.
- A missing or unusable phone number stays empty.

To load a new extraction, from `backend` (this deletes the current listings):

```powershell
Copy-Item ..\data\osm_listings.csv ..\data\listings.csv
mysql -u root -p -e "TRUNCATE TABLE business_listings.listing_master"
python -m scripts.import_listings
```

Then regenerate the dump from the project folder:

```powershell
mysqldump -u root -p --databases business_listings --no-tablespaces --set-gtid-purged=OFF --default-character-set=utf8mb4 --result-file=database/business_listings_dump.sql
```

Finally, put the attribution comment back at the top of the dump and update the
figures in this README and in `data/LICENSE.md`.

### Live collection script

`scripts/scraper.py` queries the
[Private.coffee Overpass server](https://overpass.private.coffee/) for 10 Indian
cities, with one request per city, pauses, timeouts and limited retries. **It did
not produce any of the data here.** On 4 December 2026 `overpass-api.de` refused a
browser test query with HTTP 406 (its
[usage policy](https://wiki.openstreetmap.org/wiki/Overpass_API) also discourages
use by applications), and the Private.coffee server returned its own database
errors. The script has been tested with simulated responses only.

### Sample data for development

`python -m scripts.generate_sample_data` writes fictional records to
`data/sample_listings.csv`, with the source `Synthetic Sample`. They are not part of
the dataset. If any are imported, the dashboard shows a notice saying they are
fictional.

## Reports

- **City:** the 15 cities with the most listings. A note under the chart states how
  many cities and listings are not drawn; the City filter lists every city.
- **Category:** every category, largest first, in a scrolling panel.
- **Source:** a donut chart. With one source it has one segment.

The API returns complete reports; the 15-city limit is applied only on screen.

## Duplicate handling

Two listings are duplicates when business name, address and city match after
normalising Unicode, whitespace and letter case. A SHA-256 hash of those three
values is stored in `dedupe_key`, which has a unique index, so MySQL enforces the
rule even for simultaneous requests. Only a violation of that index is counted as a
duplicate. Phone, category and source do not affect it, and the first stored version
is kept. If MySQL cancels an import because of a deadlock, it is retried up to five
times.

## Tests

With MySQL running and `business_listings_test` created:

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python -m pytest
```

The tests rebuild `listing_master` in the test database only, and refuse to run if
`TEST_DB_NAME` does not end in `_test` or equals `DB_NAME`.

## Challenges and limitations

- Live collection was blocked during development, so an offline OpenStreetMap
  extract was used. The data is a snapshot and has a single source.
- OpenStreetMap address coverage in India is uneven, and city names are not
  standardised (see Data quality).
- Duplicate detection is exact after normalisation. "MG Road" and "M.G. Road" count
  as different addresses.
- Name search uses `LIKE '%term%'`, which scans the table. This is fine at this size
  but would need a full-text index for large data.
- The API has no authentication, including bulk insert. Run it locally only.
- The charting library makes the production JavaScript bundle about 670 kB
  (195 kB compressed), and Vite prints a size warning.
- Bulk insert writes one row at a time so duplicates can be identified exactly. This
  is fine for the 1000-row request limit.
- The offline extraction was run on Windows. The application, database import and
  tests were run on Linux; their Windows commands have not been verified.
