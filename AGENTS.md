# AGENTS.md — Project Context for AI Agents

## Project Summary

ETL pipeline for fetching Indian death registration data from data.gov.in into PostgreSQL, visualized with Grafana dashboards. Runs via Docker Compose.

## Tech Stack

- Python 3.12 (ETL with `datagovindia` library)
- PostgreSQL 15 (data store)
- Grafana 10.4 (visualization with Geomap for choropleth maps)
- Docker Compose (orchestration)

## Key Files

| File | Purpose |
|---|---|
| `etl.py` | Main ETL script — fetches, transforms, upserts data |
| `datasets.yml` | Dataset registry — add datasets here |
| `schema.sql` | PostgreSQL schema — auto-runs on first DB start |
| `Dockerfile` | Container for etl.py |
| `docker-compose.yml` | Orchestrates postgres + etl + grafana |
| `dashboards/` | Grafana dashboard JSON files |
| `geojson/` | India state/district GeoJSON boundary files |
| `seed.py` | Generate synthetic test data |
| `.env` | API key + DB creds (git-ignored) |

## Commands

- `docker compose up` — start all services (creates DB, runs ETL, starts Grafana)
- `docker compose run --rm etl python etl.py --validate` — dry-run ETL
- `docker compose run --rm etl python etl.py --rebuild` — truncate and reimport
- `docker compose run --rm etl python seed.py` — seed with synthetic data
- Grafana at http://localhost:3000 (anonymous view access, no login needed)

## Adding a Dataset

1. Find the data.gov.in resource UUID via `datagovindia search`
2. Add an entry to `datasets.yml` with field mapping
3. Rebuild ETL container: `docker compose build etl`
4. Run ETL: `docker compose run --rm etl`

## Architecture

```
data.gov.in (OGD API) ---> Python ETL (etl.py) ---> PostgreSQL <--> Grafana
                              |
                       datasets.yml (config)
```

## Data Schema

Single flat table `death_counts` with columns: date, year, month, day, state, district, region, gender, age_group, cause, event, value, unit, source. New datasets with new dimensions use existing columns (no schema changes needed).