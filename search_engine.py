"""
Does the actual similarity search against mongo.

Plain self-hosted MongoDB doesn't have a native vector index like Atlas
Search does, so cosine similarity is computed by hand inside an
aggregation pipeline using $zip + $multiply + $sum, which is basically a
manual dot product (vectors are already normalized in clip_engine.py so
dot product == cosine similarity here).

This obviously doesn't scale to a huge catalog (no ANN index, it's a
full scan every query) but for a project-scale catalog it's instant and
it's honestly closer to what the "multi-dimensional mathematical
similarity queries via aggregated calculation pipelines" idea in the
brief is asking for than just calling Atlas Search would be.
"""

from db import products_col


def build_similarity_pipeline(query_vector, filters=None, limit=24):
    match_stage = {}

    if filters:
        if filters.get("category"):
            match_stage["category"] = filters["category"]
        if filters.get("max_price"):
            match_stage["price_inr"] = {"$lte": filters["max_price"]}
        if filters.get("season"):
            match_stage["season"] = filters["season"]

    pipeline = []

    if match_stage:
        pipeline.append({"$match": match_stage})

    pipeline += [
        {
            "$addFields": {
                "similarity": {
                    "$sum": {
                        "$map": {
                            "input": {"$zip": {"inputs": ["$embedding", query_vector]}},
                            "as": "pair",
                            "in": {"$multiply": [{"$arrayElemAt": ["$$pair", 0]},
                                                  {"$arrayElemAt": ["$$pair", 1]}]},
                        }
                    }
                }
            }
        },
        {"$sort": {"similarity": -1}},
        {"$limit": limit},
        {"$project": {"embedding": 0}},  # don't ship the 512-float vector back to the client
    ]

    return pipeline


def search(query_vector, filters=None, limit=24):
    pipeline = build_similarity_pipeline(query_vector, filters, limit)
    return list(products_col.aggregate(pipeline))
