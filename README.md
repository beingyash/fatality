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
