"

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
