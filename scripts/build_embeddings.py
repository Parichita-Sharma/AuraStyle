"""
Precomputes CLIP image embeddings for every product in the catalog and
dumps them to embeddings.json (id -> 512 dim vector).

Why precompute instead of running CLIP on every request:
running the vision encoder on 70 images at request time would make every
search take several seconds. We only need to embed the catalog once, then
at search time we just embed the (much smaller) text/image query and
compare against these cached vectors.

Run this:
    python scripts/build_embeddings.py

Re-run it whenever products.csv changes or new images are added.
"""

import csv
import json
import os
import sys
import time

import torch
from PIL import Image
from transformers import CLIPModel, CLIPProcessor

MODEL_NAME = "openai/clip-vit-base-patch32"

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PRODUCTS_CSV = os.path.join(BASE_DIR, "data", "products.csv")
IMAGES_DIR = os.path.join(BASE_DIR, "static", "product_images")
OUT_FILE = os.path.join(BASE_DIR, "data", "embeddings.json")


def load_products():
    with open(PRODUCTS_CSV, newline="") as f:
        return list(csv.DictReader(f))


def main():
    products = load_products()
    print(f"loaded {len(products)} products from csv")

    print(f"loading {MODEL_NAME} (first run downloads ~600mb, then it's cached)...")
    t0 = time.time()
    model = CLIPModel.from_pretrained(MODEL_NAME)
    processor = CLIPProcessor.from_pretrained(MODEL_NAME)
    model.eval()
    print(f"model loaded in {time.time() - t0:.1f}s")

    device = "cuda" if torch.cuda.is_available() else "cpu"
    model.to(device)
    print(f"running on {device}")

    embeddings = {}

    for i, row in enumerate(products):
        pid = row["product_id"]
        img_path = os.path.join(IMAGES_DIR, row["image_file"])

        if not os.path.exists(img_path):
            print(f"  WARNING missing image for product {pid}: {img_path}, skipping")
            continue

        image = Image.open(img_path).convert("RGB")
        inputs = processor(images=image, return_tensors="pt").to(device)

        with torch.no_grad():
            feats = model.get_image_features(**inputs)
            if not torch.is_tensor(feats):
                feats = feats[0] if isinstance(feats, (tuple, list)) else feats.pooler_output
            feats = feats / feats.norm(p=2, dim=-1, keepdim=True)  # normalize so dot product = cosine sim

        embeddings[pid] = feats[0].cpu().tolist()

        if (i + 1) % 10 == 0 or i == len(products) - 1:
            print(f"  embedded {i + 1}/{len(products)}")

    with open(OUT_FILE, "w") as f:
        json.dump(embeddings, f)

    print(f"\nsaved {len(embeddings)} embeddings to {OUT_FILE}")


if __name__ == "__main__":
    main()
