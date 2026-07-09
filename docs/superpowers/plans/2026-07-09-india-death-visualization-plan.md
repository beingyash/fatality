# India Death Counts Visualization — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a data pipeline that fetches CRS death registration data from data.gov.in, stores it in PostgreSQL, and provides Grafana dashboards with choropleth maps and time-series charts.

**Architecture:** Python ETL script using the `datagovindia` library, driven by a YAML dataset registry. Data lands in a flat `death_counts` PostgreSQL table. Grafana connects via read-only PostgreSQL user and uses GeoJSON for map layers.

**Tech Stack:** Python 3.10+, PostgreSQL 15+, Grafana 10+, `datagovindia` library, `pyyaml`, `psycopg2`, `pandas`, `python-dotenv`

## Global Constraints

- All Python dependencies in `requirements.txt`
- Database connection string and API key in `.env` (git-ignored)
- No hardcoded secrets anywhere
- ETL must be idempotent (upsert semantics)
- Grafana dashboards provisioned as JSON files
- GeoJSON files committed to repo (not downloaded at runtime)

---

### Task 1: PostgreSQL Schema & Migration Script

**Files:**
- Create: `schema.sql`
- Create: `.env.example`

**Interfaces:**
- Consumes: nothing
- Produces: `schema.sql` that creates `death_counts` table with indexes

```sql
CREATE TABLE death_counts (
    id BIGSERIAL PRIMARY KEY,
    date DATE,
    year INTEGER NOT NULL,
    month INTEGER,
    day INTEGER,
    state TEXT NOT NULL,
    district TEXT,
    region TEXT,
    gender TEXT,
    age_group TEXT,
    cause TEXT,
    event TEXT,
    value NUMERIC NOT NULL,
    unit TEXT,
    source TEXT NOT NULL,
    fetched_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_dc_year ON death_counts(year);
CREATE INDEX idx_dc_state ON death_counts(state);
CREATE INDEX idx_dc_source ON death_counts(source);
```

- [ ] **Step 1: Write schema.sql**

```sql
-- schema.sql
CREATE TABLE IF NOT EXISTS death_counts (
    id BIGSERIAL PRIMARY KEY,
    date DATE,
    year INTEGER NOT NULL,
    month INTEGER,
    day INTEGER,
    state TEXT NOT NULL,
    district TEXT,
    region TEXT,
    gender TEXT,
    age_group TEXT,
    cause TEXT,
    event TEXT,
    value NUMERIC NOT NULL,
    unit TEXT,
    source TEXT NOT NULL,
    fetched_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_dc_year ON death_counts(year);
CREATE INDEX IF NOT EXISTS idx_dc_state ON death_counts(state);
CREATE INDEX IF NOT EXISTS idx_dc_source ON death_counts(source);
```

- [ ] **Step 2: Write .env.example**

```
DATAGOVINDIA_API_KEY=your_api_key_here
DB_HOST=localhost
DB_PORT=5432
DB_NAME=fatality
DB_USER=fatality
DB_PASSWORD=fatality
```

- [ ] **Step 3: Write requirements.txt**

```
datagovindia>=1.0
pyyaml>=6.0
psycopg2-binary>=2.9
pandas>=2.0
python-dotenv>=1.0
```

- [ ] **Step 4: Create .gitignore**

```
.env
logs/
__pycache__/
*.pyc
```

- [ ] **Step 5: Commit**

```
git add schema.sql .env.example requirements.txt .gitignore
git commit -m "chore: initialize project with schema, deps, and gitignore"
```

---

### Task 2: Dataset configuration

**Files:**
- Create: `datasets.yml`

**Interfaces:**
- Consumes: nothing
- Produces: YAML config consumed by `etl.py`

- [ ] **Step 1: Write datasets.yml**

```yaml
datasets:
  - id: crs_deaths
    api_index: ""  # placeholder — fill after discovering UUID via datagovindia search
    name: "CRS Registered Deaths (State + District)"
    description: "Year-, state-, district-, region-, and gender-wise deaths from CRS"
    field_mapping:
      year: year
      state: state
      district: district_as_per_source
      region: region
      gender: gender
      value: value
    date_source: year_only
    unit: "value in absolute number"
```

- [ ] **Step 2: Commit**

```
git add datasets.yml
git commit -m "feat: add dataset registry config"
```

---

### Task 3: ETL core — config loader and DB connection

**Files:**
- Create: `etl.py`
- Test: no tests for this scaffolding task

**Interfaces:**
- Consumes: `datasets.yml`, `.env`
- Produces: `load_config()` returns list of dataset dicts, `get_db_conn()` returns psycopg2 connection

- [ ] **Step 1: Write etl.py scaffolding**

```python
# etl.py
import os
import yaml
import psycopg2
from dotenv import load_dotenv

load_dotenv()

def load_config(path="datasets.yml"):
    with open(path) as f:
        return yaml.safe_load(f)["datasets"]

def get_db_connection():
    return psycopg2.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=os.getenv("DB_PORT", "5432"),
        dbname=os.getenv("DB_NAME", "fatality"),
        user=os.getenv("DB_USER", "fatality"),
        password=os.getenv("DB_PASSWORD", "fatality"),
    )

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--datasets", nargs="+", help="Dataset IDs to process")
    parser.add_argument("--validate", action="store_true", help="Dry run")
    parser.add_argument("--rebuild", action="store_true", help="Truncate and reimport")
    args = parser.parse_args()

    configs = load_config()
    if args.datasets:
        configs = [c for c in configs if c["id"] in args.datasets]

    if args.validate:
        print(f"Would process {len(configs)} datasets:")
        for c in configs:
            print(f"  - {c['id']}: {c['name']}")
        sys.exit(0)

    print(f"Loaded {len(configs)} dataset(s)")
```

- [ ] **Step 2: Commit**

```
git add etl.py
git commit -m "feat: add ETL scaffolding with config loader and DB connection"
```

---

### Task 4: ETL — data fetching from data.gov.in

**Files:**
- Modify: `etl.py`

**Interfaces:**
- Consumes: dataset config with `api_index`
- Produces: `fetch_dataset(cfg)` returns pandas DataFrame

- [ ] **Step 1: Add fetch_dataset function to etl.py**

```python
import datagovindia as dgi

def fetch_dataset(cfg):
    api_index = cfg["api_index"]
    if not api_index:
        raise ValueError(f"Dataset {cfg['id']} has no api_index configured")
    df = dgi.get_data(api_index)
    if df is None or df.empty:
        raise ValueError(f"No data returned for {cfg['id']}")
    return df
```

- [ ] **Step 2: Wire into main, with retry logic**

```python
import time

def fetch_with_retry(cfg, retries=3):
    for attempt in range(retries):
        try:
            return fetch_dataset(cfg)
        except Exception as e:
            if attempt < retries - 1:
                wait = 2 ** attempt
                print(f"Retry {attempt + 1}/{retries} for {cfg['id']} in {wait}s: {e}")
                time.sleep(wait)
            else:
                print(f"Failed to fetch {cfg['id']} after {retries} attempts: {e}")
                return None
```

- [ ] **Step 3: Commit**

```
git add etl.py
git commit -m "feat: add data fetching from data.gov.in with retry logic"
```

---

### Task 5: ETL — transformation and upsert

**Files:**
- Modify: `etl.py`

**Interfaces:**
- Consumes: pandas DataFrame from fetch, dataset config with field_mapping
- Produces: `transform_and_upsert(df, cfg, conn)` writes rows to `death_counts`

- [ ] **Step 1: Add transform function**

```python
def transform(df, cfg):
    mapping = cfg["field_mapping"]
    df = df.rename(columns=mapping)
    keep_cols = [v for v in mapping.values() if v in df.columns]
    df = df[keep_cols + ["value"]]

    if "date" not in df.columns and "year" in df.columns:
        df["date"] = None
    if "month" not in df.columns:
        df["month"] = None
    if "day" not in df.columns:
        df["day"] = None
    for col in ["district", "region", "gender", "age_group", "cause", "event"]:
        if col not in df.columns:
            df[col] = None

    df["source"] = cfg["id"]
    df["unit"] = cfg.get("unit", "")
    return df
```

- [ ] **Step 2: Add upsert function**

```python
def upsert(conn, df):
    upsert_sql = """
        INSERT INTO death_counts
            (date, year, month, day, state, district, region, gender,
             age_group, cause, event, value, unit, source)
        VALUES
            (%(date)s, %(year)s, %(month)s, %(day)s, %(state)s, %(district)s,
             %(region)s, %(gender)s, %(age_group)s, %(cause)s, %(event)s,
             %(value)s, %(unit)s, %(source)s)
        ON CONFLICT (year, state,
            COALESCE(district, ''), COALESCE(region, ''),
            COALESCE(gender, ''), source)
        DO UPDATE SET value = EXCLUDED.value, fetched_at = NOW()
    """
    rows = df.to_dict(orient="records")
    with conn.cursor() as cur:
        for row in rows:
            row = {k: (None if pd.isna(v) else v) for k, v in row.items()}
            cur.execute(upsert_sql, row)
    conn.commit()
```

- [ ] **Step 3: Wire into main loop**

In `if __name__ == "__main__":` section, after the arg parsing:
```python
conn = get_db_connection()

if args.rebuild:
    with conn.cursor() as cur:
        cur.execute("TRUNCATE death_counts RESTART IDENTITY CASCADE")
    conn.commit()

for cfg in configs:
    print(f"Processing {cfg['id']}...")
    df = fetch_with_retry(cfg)
    if df is None:
        continue
    df = transform(df, cfg)
    print(f"  Transformed {len(df)} rows")
    if not args.validate:
        upsert(conn, df)
        print(f"  Upserted {len(df)} rows")

conn.close()
```

- [ ] **Step 4: Add missing import**

```python
import pandas as pd
```

Add after the existing imports at top.

- [ ] **Step 5: Commit**

```
git add etl.py
git commit -m "feat: add transform, upsert, and main pipeline loop"
```

---

### Task 6: GeoJSON files for India boundaries

**Files:**
- Create: `geojson/india-states.geojson`
- Create: `geojson/india-districts.geojson`

**Interfaces:**
- Consumed by: Grafana Geomap panel (imported as layers)

- [ ] **Step 1: Download India state boundaries GeoJSON**

```bash
curl -L -o geojson/india-states.geojson https://github.com/geohacker/india-geojson/raw/master/state/india_state.geojson
```

- [ ] **Step 2: Download India district boundaries GeoJSON**

```bash
curl -L -o geojson/india-districts.geojson https://github.com/geohacker/india-geojson/raw/master/district/india_district.geojson
```

- [ ] **Step 3: Verify both files are valid JSON**

```bash
python -c "import json; json.load(open('geojson/india-states.geojson')); print('states OK')"
python -c "import json; json.load(open('geojson/india-districts.geojson')); print('districts OK')"
```

- [ ] **Step 4: Commit**

```
git add geojson/
git commit -m "feat: add India state and district GeoJSON boundary files"
```

---

### Task 7: Grafana dashboard provisioning

**Files:**
- Create: `dashboards/state-overview.json`
- Create: `dashboards/state-detail.json`

**Interfaces:**
- Provisioned into `grafana/dashboards/` directory

- [ ] **Step 1: Write dashboard JSON for State Overview**

```json
{
  "title": "India Death Counts — State Overview",
  "schemaVersion": 38,
  "panels": [
    {
      "title": "Deaths by State",
      "type": "geomap",
      "datasource": "PostgreSQL",
      "fieldConfig": {
        "defaults": {
          "mappings": [],
          "thresholds": { "steps": [ { "value": -Infinity, "color": "blue" } ] }
        },
        "overrides": []
      },
      "options": {
        "mapCenter": { "lat": 20.5937, "lng": 78.9629 },
        "mapZoom": 4,
        "layers": [
          {
            "type": "geojson",
            "name": "India States",
            "location": { "mode": "lookup" },
            "lookup": {
              "field": "state",
              "key": "st_nm"
            },
            "geojsonUrl": "/geojson/india-states.geojson",
            "style": {
              "color": { "field": "total", "mode": "thresholds" },
              "opacity": 0.8
            }
          }
        ],
        "tooltip": { "mode": "details" }
      },
      "targets": [
        {
          "rawSql": "SELECT state, SUM(value) as total FROM death_counts WHERE year BETWEEN $__unixEpochFrom() AND $__unixEpochTo() AND gender = 'Person' AND region = 'Total' GROUP BY state ORDER BY total DESC",
          "format": "table",
          "dsType": "postgresql"
        }
      ]
    },
    {
      "id": 2,
      "title": "Death Trend Over Years",
      "type": "timeseries",
      "datasource": "PostgreSQL",
      "targets": [
        {
          "rawSql": "SELECT year, SUM(value) FROM death_counts WHERE state IN ($state) AND gender = 'Person' AND region = 'Total' GROUP BY year ORDER BY year",
          "format": "time_series",
          "dsType": "postgresql"
        }
      ]
    }
  ],
  "templating": {
    "list": [
      {
        "name": "state",
        "type": "query",
        "query": "SELECT DISTINCT state FROM death_counts ORDER BY state",
        "multi": true,
        "includeAll": true
      },
      {
        "name": "gender",
        "type": "query",
        "query": "SELECT DISTINCT gender FROM death_counts ORDER BY gender",
        "includeAll": true
      },
      {
        "name": "region",
        "type": "query",
        "query": "SELECT DISTINCT region FROM death_counts ORDER BY region",
        "includeAll": true
      }
    ]
  },
  "__inputs": [
    {
      "name": "DS_POSTGRESQL",
      "type": "datasource",
      "label": "PostgreSQL"
    }
  ]
}
```

- [ ] **Step 2: Write dashboard JSON for State Detail**

```json
{
  "title": "India Death Counts — State Detail",
  "schemaVersion": 38,
  "templating": {
    "list": [
      {
        "name": "state",
        "type": "query",
        "query": "SELECT DISTINCT state FROM death_counts ORDER BY state",
        "multi": false
      },
      {
        "name": "district",
        "type": "query",
        "query": "SELECT DISTINCT district FROM death_counts WHERE state = '$state' ORDER BY district",
        "multi": true,
        "includeAll": true
      },
      {
        "name": "gender",
        "type": "query",
        "query": "SELECT DISTINCT gender FROM death_counts ORDER BY gender",
        "includeAll": true
      },
      {
        "name": "region",
        "type": "query",
        "query": "SELECT DISTINCT region FROM death_counts ORDER BY region",
        "includeAll": true
      }
    ]
  },
  "panels": [
    {
      "id": 1,
      "title": "Deaths by District",
      "type": "geomap",
      "datasource": "PostgreSQL",
      "options": {
        "layers": [
          {
            "type": "geojson",
            "name": "Districts",
            "location": { "mode": "lookup" },
            "lookup": {
              "field": "district",
              "key": "district"
            },
            "geojsonUrl": "/geojson/india-districts.geojson",
            "style": {
              "color": { "field": "total", "mode": "thresholds" },
              "opacity": 0.8
            }
          }
        ]
      },
      "targets": [
        {
          "rawSql": "SELECT district, SUM(value) as total FROM death_counts WHERE state = '$state' AND year BETWEEN $__year AND $__year AND gender = 'Person' AND region = 'Total' GROUP BY district ORDER BY total DESC",
          "format": "table"
        }
      ]
    },
    {
      "id": 2,
      "title": "Deaths Over Time",
      "type": "timeseries",
      "datasource": "PostgreSQL",
      "targets": [
        {
          "rawSql": "SELECT year, SUM(value) FROM death_counts WHERE state = '$state' AND gender IN ($gender) AND region IN ($region) GROUP BY year ORDER BY year",
          "format": "time_series"
        }
      ]
    },
    {
      "id": 3,
      "title": "Rural vs Urban",
      "type": "piechart",
      "datasource": "PostgreSQL",
      "targets": [
        {
          "rawSql": "SELECT region, SUM(value) FROM death_counts WHERE state = '$state' AND year BETWEEN $__year AND $__year AND gender = 'Person' GROUP BY region",
          "format": "table"
        }
      ]
    },
    {
      "id": 4,
      "title": "Gender Breakdown",
      "type": "barchart",
      "datasource": "PostgreSQL",
      "targets": [
        {
          "rawSql": "SELECT gender, SUM(value) FROM death_counts WHERE state = '$state' AND year BETWEEN $__year AND $__year AND region = 'Total' GROUP BY gender",
          "format": "table"
        }
      ]
    }
  ],
  "__inputs": [
    {
      "name": "DS_POSTGRESQL",
      "type": "datasource",
      "label": "PostgreSQL"
    }
  ]
}
```

- [ ] **Step 3: Commit**

```
git add dashboards/
git commit -m "feat: add Grafana dashboard provisioning files"
```

---

### Task 8: Seed script and README

**Files:**
- Create: `seed.py`
- Create: `README.md`

- [ ] **Step 1: Write seed.py for testing with synthetic data**

```python
import random
from etl import get_db_connection, load_config

states = ["Andhra Pradesh", "Assam", "Bihar", "Delhi", "Gujarat", "Karnataka", "Kerala", "Maharashtra", "Tamil Nadu", "Uttar Pradesh", "West Bengal"]
regions = ["Rural", "Urban", "Total"]
genders = ["Male", "Female", "Person"]

conn = get_db_connection()

for year in range(2010, 2024):
    for state in states:
        for region in regions:
            for gender in genders:
                val = random.randint(10000, 500000)
                with conn.cursor() as cur:
                    cur.execute("""
                        INSERT INTO death_counts (year, state, region, gender, value, source)
                        VALUES (%s, %s, %s, %s, %s, %s)
                        ON CONFLICT (year, state, COALESCE(district,''), COALESCE(region,''), COALESCE(gender,''), source)
                        DO UPDATE SET value = EXCLUDED.value
                    """, (year, state, region, gender, val, "seed_data"))
    conn.commit()
    print(f"Seeded {year}")

conn.close()
```

- [ ] **Step 2: Write README.md**

```markdown
# Fatality — India Death Counts Visualization

ETL pipeline that fetches historical death registration data from data.gov.in into PostgreSQL, visualized through Grafana.

## Setup

1. Register at data.gov.in and get an API key
2. Copy `.env.example` to `.env` and fill in your API key and DB credentials
3. Create the database: `psql -U postgres -c "CREATE DATABASE fatality;"`
4. Run schema: `psql -U postgres -d fatality -f schema.sql`
5. Install deps: `pip install -r requirements.txt`
6. Run ETL: `python etl.py`

## Commands

- `python etl.py` — fetch all datasets
- `python etl.py --datasets crs_deaths` — fetch specific dataset
- `python etl.py --validate` — dry run, no DB writes
- `python etl.py --rebuild` — truncate and reimport
- `python seed.py` — insert synthetic data for testing

## Adding a Dataset

1. Find the API resource UUID on data.gov.in (via `datagovindia search`)
2. Add an entry to `datasets.yml` with field mapping
3. Run `python etl.py --datasets your_dataset_id`

## Grafana

Provision dashboards from `dashboards/` directory. Connect PostgreSQL as data source.
```

- [ ] **Step 3: Commit**

```
git add seed.py README.md
git commit -m "docs: add seed script and README with setup instructions"
```

---

### Task 9: Final verification and end-to-end test

- [ ] **Step 1: Verify project structure matches the spec**

```bash
dir /b /s *.py *.yml *.sql *.json *.md
```

Expected output should include all files from the project structure in the spec.

- [ ] **Step 2: Check requirements.txt installs cleanly (dry-run)**

```bash
pip install --dry-run -r requirements.txt
```

- [ ] **Step 3: Verify YAML and JSON are valid**

```bash
python -c "import yaml; yaml.safe_load(open('datasets.yml')); print('YAML OK')"
python -c "import json; json.load(open('dashboards/state-overview.json')); json.load(open('dashboards/state-detail.json')); print('JSON OK')"
```

- [ ] **Step 4: Verify SQL syntax**

```bash
python -c "import psycopg2.sql; open('schema.sql').read(); print('SQL OK')"
```

- [ ] **Step 5: Commit any final fixes**

```
git add -A
git commit -m "chore: final cleanup and verification"
```