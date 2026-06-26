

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

# on-model vs flat-lay depending on category, per what looks better for
# each kind of item - dresses/skirts/shirts read better worn, shoes/hats
# look cleaner laid flat or on a plain background
ON_MODEL_CATEGORIES = {"dress", "skirt", "shirt", "longsleeve", "outwear", "t-shirt", "pants", "shorts"}
FLAT_LAY_CATEGORIES = {"shoes", "hat"}

# pexels search is picky about garment nouns, map our internal category
# names to words people actually tag photos with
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


def search_pexels(query, per_page=15):
    headers = {"Authorization": API_KEY}
    params = {"query": query, "per_page": per_page, "orientation": "portrait"}
    resp = requests.get(SEARCH_URL, headers=headers, params=params, timeout=15)
    resp.raise_for_status()
    return resp.json().get("photos", [])


def pick_unused_photo(photos, used_urls):
   
    for photo in photos:
        url = photo["src"]["large"]
        if url not in used_urls:
            return photo
    return None  # every result in this batch is already used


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
    used_urls = set()

    for i, row in enumerate(rows):
        category = row["category"]
        color = row["color"]
        query = build_query(category, color)
        dest_path = os.path.join(IMAGES_DIR, row["image_file"])

        try:
            photos = search_pexels(query)
            photo = pick_unused_photo(photos, used_urls)

            if not photo:
                # either no results, or every result we got back was
                # already claimed by an earlier product - widen the net
                # with a more generic query (drop the color)
                photos = search_pexels(CATEGORY_SEARCH_TERM.get(category, category))
                photo = pick_unused_photo(photos, used_urls)

            if not photo:
                print(f"  [{i+1}/{len(rows)}] {row['image_file']}: no unused match for '{query}', skipped")
                failures.append(row["image_file"])
                continue

            image_url = photo["src"]["large"]
            used_urls.add(image_url)
            download_image(image_url, dest_path)
            print(f"  [{i+1}/{len(rows)}] {row['image_file']}: '{query}' -> downloaded")

        except requests.exceptions.RequestException as e:
            print(f"  [{i+1}/{len(rows)}] {row['image_file']}: ERROR {e}, skipped")
            failures.append(row["image_file"])

        # pexels free tier is 200req/hr, this is well under that, but a
        # small delay is just being a polite api citizen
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