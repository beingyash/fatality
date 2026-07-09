# India Death Counts Visualization — Design Spec

## Overview

A data pipeline that fetches historical death count data for Indian states/districts from data.gov.in (via the OGD API), stores it in PostgreSQL, and visualizes it in Grafana dashboards with interactive maps and time-series charts.

## Architecture

`
data.gov.in (OGD API) ---> Python ETL (datagovindia) ---> PostgreSQL <--> Grafana
                                     |
                              datasets.yml (config)
`

Three tiers:
- ETL Engine: Python script using the datagovindia library, driven by a YAML dataset registry
- PostgreSQL: Single-table schema (death_counts) storing all records with nullable dimension columns
- Grafana: Dashboards with choropleth maps and time-series, connected to PostgreSQL as read-only data source

## PostgreSQL Schema

Single flat table. Nullable text columns for every possible dimension -- no joins, no schema changes when new datasets are added.

`sql
CREATE TABLE death_counts (
    id BIGSERIAL PRIMARY KEY,
    date DATE,                    -- exact date if available, else NULL
    year INTEGER NOT NULL,        -- always populated
    month INTEGER,                -- 1-12, NULL if not available
    day INTEGER,                  -- 1-31, NULL if not available
    state TEXT NOT NULL,
    district TEXT,
    region TEXT,                  -- Rural, Urban, Total, or NULL
    gender TEXT,                  -- Male, Female, Person, or NULL
    age_group TEXT,               -- e.g. 0-4, 5-14, or NULL
    cause TEXT,                   -- cause category, or NULL
    event TEXT,                   -- event name, or NULL
    value NUMERIC NOT NULL,
    unit TEXT,
    source TEXT NOT NULL,         -- dataset identifier
    fetched_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_dc_year ON death_counts(year);
CREATE INDEX idx_dc_state ON death_counts(state);
`

Unique constraint: (year, state, COALESCE(district,''), COALESCE(region,''), COALESCE(gender,''), source).

## ETL Pipeline

### Components

- etl.py -- single Python script
- datasets.yml -- YAML config with API index, field mappings, metadata
- .env -- DATAGOVINDIA_API_KEY and DB connection string (git-ignored)

### Dataset Configuration

datasets:
  - id: crs_deaths
    api_index: <ogd-resource-uuid>
    name: CRS Registered Deaths (State + District)
    field_mapping:
      year: year
      state: state
      district: district_as_per_source
      region: region
      gender: gender
      value: value
    date_source: year_only
    unit: value in absolute number

### Flow

1. Read datasets.yml
2. For each dataset: datagovindia.get_data(api_index) -> pandas DataFrame
3. Apply field_mapping to rename columns
4. Populate date/year/month/day from available columns
5. Batch upsert into death_counts
6. Log row counts, errors, duplicates

### Error Handling

- 3 retries with exponential backoff on API failure
- Schema mismatches: log warning, skip dataset, continue
- Duplicate rows: upsert handles gracefully
- Logs to stdout + rotating file in logs/

## Grafana Dashboards

### GeoJSON Mapping

State/district boundaries from standard India GeoJSON. ETL normalizes state names to match GeoJSON property keys via a lookup dictionary.

### Dashboard 1: State Overview

- Choropleth map of India colored by death count. Year range slider.
- Summary panel: total deaths, YoY change, top/bottom states
- Data table: all states ranked
- Filters: Year (range), Region, Gender

### Dashboard 2: State Detail

Accessed via map click or dropdown. Map zoomed to selected state at district level.
- Time series for selected state
- Rural/Urban pie chart
- Gender breakdown bar chart
- Filters: District (multi-select), Region, Gender, Year range

## Operations

- Scheduling: Windows Task Scheduler weekly, or manual run
- Adding dataset: Find API UUID -> add 5 lines to datasets.yml -> run ETL
- Grafana dashboards as JSON in dashboards/ for provisioning

## Initial Datasets

1. CRS Registered Deaths (2009-2023, state + district, by region/gender)
2. CRS Death Rates (state-level rates per thousand)

## Project Structure

fatality/
  etl.py
  datasets.yml
  .env (git-ignored)
  requirements.txt
  dashboards/
    state-overview.json
    state-detail.json
  geojson/
    india-states.geojson
    india-districts.geojson
  logs/
  docs/superpowers/specs/2026-07-09-india-death-visualization-design.md
