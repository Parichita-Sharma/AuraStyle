"""
Mongo connection + one-time catalog loader.

Schema is intentionally a bit irregular across documents (matches the
brief) - sizes is a list, but a hat only has one size, shoes use numeric
sizes vs letter sizes for clothing, etc. Nothing fancy, just stored as-is
from the csv.
"""

import csv
import os

from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv()  # pulls MONGO_URI in from .env so we don't have to set it manually every session

MONGO_URI = os.environ.get("MONGO_URI", "mongodb://localhost:27017")
DB_NAME = "aurastyle"

client = MongoClient(MONGO_URI)
db = client[DB_NAME]
products_col = db["products"]


def load_catalog_into_mongo(csv_path, embeddings_path):
    import json

    with open(embeddings_path) as f:
        embeddings = json.load(f)

    products_col.delete_many({})  # wipe and reload, this is a seed script not a migration

    docs = []
    with open(csv_path, newline="") as f:
        for row in csv.DictReader(f):
            pid = row["product_id"]
            vec = embeddings.get(pid)
            if vec is None:
                continue  # image embedding missing, skip rather than insert a broken doc

            docs.append({
                "product_id": int(pid),
                "title": row["title"],
                "category": row["category"],
                "color": row["color"],
                "price_inr": int(row["price_inr"]),
                "material": row["material"],
                "season": row["season"],
                "sizes": row["sizes"].split(";"),
                "image_file": row["image_file"],
                "embedding": vec,
            })

    if docs:
        products_col.insert_many(docs)

    products_col.create_index("category")
    products_col.create_index("product_id", unique=True)

    return len(docs)
