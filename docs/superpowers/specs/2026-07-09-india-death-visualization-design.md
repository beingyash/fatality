# India Death Counts Visualization — Design Spec

## Overview

A data pipeline that fetches historical death count data for Indian states/districts from data.gov.in (via the OGD API), stores it in PostgreSQL, and visualizes it in Grafana dashboards with interactive maps and time-series charts.

## Architecture

```
data.gov.in (OGD API)  --->  Python ETL (datagovindia)  --->  PostgreSQL  <-->  Grafana
                                     |
                              datasets.yml (config)
```

Three tiers:
- **ETL Engine:** Python script using the `datagovindia` library, driven by a YAML dataset registry
- **PostgreSQL:** Single-table schema (`death_counts`) storing all records with nullable dimension columns
- **Grafana:** Dashboards with choropleth maps and time-series, connected to PostgreSQL as read-only data source

## PostgreSQL Schema

Single flat table. Nullable text columns for every possible dimension -- no joins, no schema changes when new datasets are added.

```sql
CREATE TABLE death_counts (
    id BIGSERIAL PRIMARY KEY,
    date DATE,                    -- exact date if available, else NULL
    year INTEGER NOT NULL,        -- always populated (extracted from date or direct)
    month INTEGER,                -- 1-12, NULL if not available
    day INTEGER,                  -- 1-31, NULL if not available
    state TEXT NOT NULL,
    district TEXT,
    region TEXT,                  -- 'Rural', 'Urban', 'Total', or NULL
    gender TEXT,                  -- 'Male', 'Female', 'Person', or NULL
    age_group TEXT,               -- e.g. '0-4', '5-14', etc., or NULL
    cause TEXT,                   -- cause category, or NULL
    event TEXT,                   -- event name (e.g. '1943 Bengal Famine'), or NULL
    value NUMERIC NOT NULL,
    unit TEXT,                    -- 'value in absolute number', 'per_thousand', etc.
    source TEXT NOT NULL,         -- dataset identifier, e.g. 'crs_deaths'
    fetched_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_dc_year ON death_counts(year);
CREATE INDEX idx_dc_state ON death_counts(state);
CREATE INDEX idx_dc_source ON death_counts(source);
```

Unique constraint (for upsert): `(year, state, COALESCE(district,''), COALESCE(region,''), COALESCE(gender,''), source)`.

## ETL Pipeline

### Components

- **`etl.py`** -- single Python script, entry point for all operations
- **`datasets.yml`** -- YAML config listing each dataset with its API index, field mappings, and metadata
- **`.env`** -- environment variables (DATAGOVINDIA_API_KEY, DB connection string) -- not committed

### Dataset Configuration

```yaml
datasets:
  - id: crs_deaths
    api_index: "<ogd-resource-uuid>"
    name: "CRS Registered Deaths (State + District)"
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

### Flow

1. Read `datasets.yml`
2. For each dataset: call `datagovindia.get_data(api_index)` -> pandas DataFrame
3. Apply `field_mapping` to rename columns to DB column names
4. Populate date dimension columns based on available data and `date_source` hint
5. Batch upsert into `death_counts` using conflict target
6. Log row counts, errors, and duplicates

### Commands

- `python etl.py` -- run all datasets
- `python etl.py --datasets crs_deaths` -- run specific dataset
- `python etl.py --validate` -- dry-run, no DB writes
- `python etl.py --rebuild` -- truncate and re-import all

### Error Handling

- 3 retries with exponential backoff on API failure
- Schema mismatches: log warning, skip dataset, continue
- Duplicate rows: upsert handles gracefully
- Logs to stdout + rotating file in `logs/`

## Grafana Dashboards

### Data Source

- PostgreSQL read-only user
- Connection string from `.env`, provisioned via Grafana's provisioning YAML

### GeoJSON Mapping

State/district boundaries from standard India GeoJSON (e.g., [india-geojson](https://github.com/geohacker/india-geojson)). ETL normalizes state names to match GeoJSON property keys via a lookup dictionary.

### Dashboard 1: State Overview

- **Choropleth map** -- India states colored by death count. Year range slider filter.
- **Summary panel** -- total deaths, year-over-year change, top/bottom states
- **Data table** -- all states ranked by death count
- Filters: Year (range slider), Region, Gender

### Dashboard 2: State Detail

Accessible via map click or dropdown. Same map but zoomed to selected state showing district-level data.
- **Time series** -- death trend for the selected state
- **Rural/Urban pie chart**
- **Gender breakdown bar chart**
- Filters: District (multi-select), Region, Gender, Year range

## Operations

- **Scheduling:** Windows Task Scheduler for weekly runs, or manual execution
- **Adding a new dataset:** Find API UUID on data.gov.in -> add 5 lines to `datasets.yml` -> run ETL
- **Future: LLM curator** -- an agent that reads dataset descriptions on data.gov.in and auto-generates `datasets.yml` entries
- Grafana dashboards committed as JSON to `dashboards/` for provisioning

## Initial Datasets

1. **CRS Registered Deaths** (2009-2023, state + district, by region/gender) -- primary dataset
2. **CRS Death Rates** (state-level rates per thousand) -- secondary, for per-capita insights

## Project Structure

```
fatality/
├── etl.py                    # ETL pipeline entry point
├── datasets.yml              # Dataset registry
├── .env                      # API keys, DB connection (git-ignored)
├── requirements.txt         # Python dependencies
├── dashboards/
│   ├── state-overview.json
│   └── state-detail.json
├── geojson/
│   ├── india-states.geojson
│   └── india-districts.geojson
├── logs/
└── docs/
    └── superpowers/specs/
        └── 2026-07-09-india-death-visualization-design.md
```