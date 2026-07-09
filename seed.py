import random
import sys
import os
sys.path.insert(0, os.path.dirname(__file__))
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
