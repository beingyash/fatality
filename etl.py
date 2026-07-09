import os
import sys
import time
import yaml
import psycopg2
import datagovindia as dgi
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
