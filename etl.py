import os
import sys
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
