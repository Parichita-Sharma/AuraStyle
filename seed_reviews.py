

import os
import random
from datetime import datetime, timedelta

from db import db, products_col

reviews_col = db["reviews"]

random.seed(7)  # deterministic, so reviews don't reshuffle every time this runs

REVIEWER_FIRST = [
    "Ananya", "Priya", "Riya", "Sneha", "Kavya", "Ishita", "Aditi", "Meera",
    "Tanvi", "Pooja", "Neha", "Simran", "Vidya", "Aarav", "Rohan", "Karan",
    "Dev", "Arjun", "Yash", "Nikhil", "Sahil", "Vivaan",
]

REVIEWER_LAST = [
    "S.", "K.", "R.", "M.", "P.", "T.", "N.", "G.", "B.", "D.",
]

# kept short and varied on purpose - generic enough to apply to any
# garment, specific enough to not read like lorem ipsum
POSITIVE_TEMPLATES = [
    "Fits exactly as expected, the {material} feels good quality for the price.",
    "Color is true to the photos, really happy with this one.",
    "Ordered for a {season_lower} trip and it worked out perfectly.",
    "Good value for ₹{price}, would buy again in another color.",
    "Comfortable and the stitching feels solid, no complaints so far.",
    "Better than I expected from the pictures, fits true to size.",
    "This has become a staple in my wardrobe, wear it constantly.",
    "Material is breathable and doesn't feel cheap at all.",
]

NEUTRAL_TEMPLATES = [
    "Decent for the price, though the {material} runs a little thin.",
    "Good overall, sizing felt slightly off so consider going one size up.",
    "Color is a shade lighter in person compared to the photos.",
    "Does the job, nothing exceptional but no major issues either.",
]

CRITICAL_TEMPLATES = [
    "Was expecting better stitching at this price point.",
    "Runs smaller than expected, had to exchange for a bigger size.",
    "Decent but took longer to arrive than the estimate.",
]

def generate_review_text(rating, product):
    material = product.get("material", "fabric")
    season_lower = product.get("season", "season").lower()
    price = product.get("price_inr", 0)

    if rating >= 4:
        template = random.choice(POSITIVE_TEMPLATES)
    elif rating == 3:
        template = random.choice(NEUTRAL_TEMPLATES)
    else:
        template = random.choice(CRITICAL_TEMPLATES)

    return template.format(material=material, season_lower=season_lower, price=price)


def random_date_within_days(days_back):
    offset = random.randint(0, days_back)
    return (datetime.now() - timedelta(days=offset)).strftime("%d %b %Y")


def generate_reviews_for_product(product):
    count = random.randint(3, 6)
    reviews = []

    for _ in range(count):
        # weighted toward positive, like real review distributions tend to be
        rating = random.choices([5, 4, 3, 2], weights=[45, 35, 15, 5])[0]
        name = f"{random.choice(REVIEWER_FIRST)} {random.choice(REVIEWER_LAST)}"

        reviews.append({
            "product_id": product["product_id"],
            "reviewer_name": name,
            "rating": rating,
            "text": generate_review_text(rating, product),
            "date": random_date_within_days(180),
            "verified_purchase": random.random() > 0.15,
        })

    return reviews


def main():
    reviews_col.delete_many({})

    all_products = list(products_col.find({}))
    total_reviews = 0

    for product in all_products:
        reviews = generate_reviews_for_product(product)
        reviews_col.insert_many(reviews)
        total_reviews += len(reviews)

    reviews_col.create_index("product_id")

    print(f"generated {total_reviews} reviews across {len(all_products)} products")


if __name__ == "__main__":
    main()