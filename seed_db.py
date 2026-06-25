"""
Run this once before starting the flask app for the first time, and
again any time products.csv or embeddings.json change.

    python seed_db.py
"""

import os

from db import load_catalog_into_mongo

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CSV_PATH = os.path.join(BASE_DIR, "data", "products.csv")
EMBEDDINGS_PATH = os.path.join(BASE_DIR, "data", "embeddings.json")

if __name__ == "__main__":
    if not os.path.exists(EMBEDDINGS_PATH):
        raise SystemExit(
            "embeddings.json not found - run `python scripts/build_embeddings.py` first"
        )

    count = load_catalog_into_mongo(CSV_PATH, EMBEDDINGS_PATH)
    print(f"seeded {count} products into mongodb")
