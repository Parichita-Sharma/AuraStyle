"""
Replaces the current product images (which came from a thrifted-clothing
dataset and look pretty rough - floor flat lays, hangers, phone camera
quality) with cleaner stock photos pulled from Pexels.

For each product, builds a search query from its category + color
(e.g. "forest green dress flat lay") and downloads the best matching
result, overwriting the old file in place. Filenames don't change, so
nothing else in the app (products.csv, embeddings, mongo) needs touching
- BUT since the actual image content is different now, embeddings.json
is stale after this runs and needs regenerating.

Usage:
    python replace_images.py

Needs a free Pexels API key - sign up at pexels.com/api, then either:
    set PEXELS_API_KEY=your_key_here     (or add it to your .env file)
"""

import csv
import os
import time

import requests
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.environ.get("PEXELS_API_KEY")
SEARCH_URL = "https://api.pexels.com/v1/search"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PRODUCTS_CSV = os.path.join(BASE_DIR, "data", "products.csv")
IMAGES_DIR = os.path.join(BASE_DIR, "static", "product_images")

ON_MODEL_CATEGORIES = {"dress", "skirt", "shirt", "longsleeve", "outwear", "t-shirt", "pants", "shorts"}
FLAT_LAY_CATEGORIES = {"shoes", "hat"}

CATEGORY_SEARCH_TERM = {
    "dress": "dress",
    "hat": "hat",
    "longsleeve": "sweater",
    "outwear": "jacket",
    "pants": "trousers",
    "shirt": "shirt",
    "shoes": "shoes",
    "shorts": "shorts",
    "skirt": "skirt",
    "t-shirt": "tshirt",
}


def build_query(category, color):
    term = CATEGORY_SEARCH_TERM.get(category, category)
    if category in FLAT_LAY_CATEGORIES:
        return f"{color} {term} product photo"
    return f"{color} {term} fashion"


def search_pexels(query, per_page=3):
    headers = {"Authorization": API_KEY}
    params = {"query": query, "per_page": per_page, "orientation": "portrait"}
    resp = requests.get(SEARCH_URL, headers=headers, params=params, timeout=15)
    resp.raise_for_status()
    return resp.json().get("photos", [])


def download_image(url, dest_path):
    resp = requests.get(url, timeout=20)
    resp.raise_for_status()
    with open(dest_path, "wb") as f:
        f.write(resp.content)


def main():
    if not API_KEY:
        raise SystemExit(
            "PEXELS_API_KEY not set - add it to your .env file or set it as an env var"
        )

    with open(PRODUCTS_CSV, newline="") as f:
        rows = list(csv.DictReader(f))

    print(f"replacing images for {len(rows)} products...\n")

    failures = []

    for i, row in enumerate(rows):
        category = row["category"]
        color = row["color"]
        query = build_query(category, color)
        dest_path = os.path.join(IMAGES_DIR, row["image_file"])

        try:
            photos = search_pexels(query)
            if not photos:
                photos = search_pexels(CATEGORY_SEARCH_TERM.get(category, category))

            if not photos:
                print(f"  [{i+1}/{len(rows)}] {row['image_file']}: no results for '{query}', skipped")
                failures.append(row["image_file"])
                continue

            image_url = photos[0]["src"]["large"]
            download_image(image_url, dest_path)
            print(f"  [{i+1}/{len(rows)}] {row['image_file']}: '{query}' -> downloaded")

        except requests.exceptions.RequestException as e:
            print(f"  [{i+1}/{len(rows)}] {row['image_file']}: ERROR {e}, skipped")
            failures.append(row["image_file"])

        time.sleep(0.3)

    print(f"\ndone. {len(rows) - len(failures)}/{len(rows)} images replaced.")
    if failures:
        print(f"failed: {failures}")

    print("\nIMPORTANT: images changed, so embeddings.json is now stale.")
    print("run these next, in order:")
    print("  python scripts/build_embeddings.py")
    print("  python seed_db.py")


if __name__ == "__main__":
    main()