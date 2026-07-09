# Fatality — India Death Counts Visualization

ETL pipeline that fetches Indian death registration data from data.gov.in into PostgreSQL, visualized through Grafana dashboards with choropleth maps and time-series charts.

## Quick Start

1. Register at https://data.gov.in and get an API key (free)
2. Copy `.env.example` to `.env` and add your API key
3. Run everything:

```bash
docker compose up
```

This starts PostgreSQL (with schema auto-applied), runs the ETL to fetch data, and starts Grafana on http://localhost:3000 (no login needed).

## Commands

```bash
# Start all services
docker compose up -d

# Dry-run ETL (check what would be fetched)
docker compose run --rm etl python etl.py --validate

# Rebuild data (truncate and reimport)
docker compose run --rm etl python etl.py --rebuild

# Seed with synthetic test data
docker compose run --rm etl python seed.py

# Rebuild the ETL container (after changing datasets.yml)
docker compose build etl

# Stop everything
docker compose down
```

## Adding a Dataset

1. Find the API resource UUID on data.gov.in (via `datagovindia search` or the portal)
2. Add an entry to `datasets.yml` with field mapping
3. Rebuild and run: `docker compose build etl && docker compose run --rm etl`

## Dashboards

Two pre-built Grafana dashboards are provisioned automatically:

- **State Overview** — choropleth map of India with year/gender/region filters
- **State Detail** — drill-down to district-level map, time series, and breakdowns

## Project Structure

```
├── etl.py                    # ETL pipeline
├── datasets.yml              # Dataset registry
├── schema.sql               # PostgreSQL schema
├── Dockerfile                 # Container for ETL
├── docker-compose.yml       # Service orchestration
├── dashboards/               # Grafana dashboard JSONs
├── geojson/                   # India boundary files
├── grafana/provisioning/      # Grafana auto-config
├── seed.py                    # Synthetic data generator
└── .env                      # Secrets (git-ignored)
```