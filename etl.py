import os
import sys
import time
import yaml
import psycopg2
import datagovindia as dgi
import pandas as pd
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

def fetch_dataset(cfg):
    api_index = cfg["api_index"]
    if not api_index:
        raise ValueError(f"Dataset {cfg['id']} has no api_index configured")
    df = dgi.get_data(api_index)
    if df is None or df.empty:
        raise ValueError(f"No data returned for {cfg['id']}")
    return df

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
