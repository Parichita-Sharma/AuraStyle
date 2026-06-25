"""
fixes the color (and material, where it's visually obvious) fields in
products.csv by actually looking at each image with CLIP, instead of the
original build_catalog.py which just assigned colors randomly.

this is a zero-shot classification trick: embed the image once, embed
a fixed list of candidate color phrases, and see which one the image is
closest to. same idea as the search itself, just turned around to
classify instead of retrieve.

run this AFTER build_embeddings.py (needs clip loaded once more, takes
under a minute for ~70 images)

    python fix_colors.py

it rewrites data/products.csv in place. back up the old one first if
you want to compare before/after.
"""

import csv
import os
import shutil

import torch
from PIL import Image
from transformers import CLIPModel, CLIPProcessor

MODEL_NAME = "openai/clip-vit-base-patch32"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PRODUCTS_CSV = os.path.join(BASE_DIR, "data", "products.csv")
IMAGES_DIR = os.path.join(BASE_DIR, "static", "product_images")
BACKUP_CSV = os.path.join(BASE_DIR, "data", "products_backup.csv")

# kept this list reasonably short on purpose - too many near-duplicate
# colors (e.g. "maroon" vs "burgundy" vs "wine") just makes clip's job
# harder and the labels less useful anyway
CANDIDATE_COLORS = [
    "black", "white", "ivory", "grey", "navy blue", "blue", "denim blue",
    "red", "burgundy", "pink", "blush pink", "orange", "rust orange",
    "yellow", "mustard yellow", "green", "olive green", "forest green",
    "brown", "tan", "beige", "purple", "plum",
]

# material stays mostly rule-based (CLIP can't reliably tell cotton from
# polyester just by looking), but at least scoped per category now so
# we don't get nonsense like a flowy summer dress randomly labeled denim
MATERIAL_BY_CATEGORY = {
    "dress": ["Cotton-Linen Blend", "Viscose Blend", "Crepe", "Satin Blend"],
    "hat": ["Cotton Twill", "Wool Blend", "Straw Weave"],
    "longsleeve": ["100% Cotton", "Cotton Blend", "Ribbed Knit"],
    "outwear": ["Wool Blend", "Denim", "Cotton Twill", "Faux Leather"],
    "pants": ["Cotton Twill", "Denim", "Cotton Blend"],
    "shirt": ["100% Cotton", "Cotton-Linen Blend", "Cotton Blend"],
    "shoes": ["Faux Leather", "Canvas", "Knit Mesh"],
    "shorts": ["Cotton Twill", "Denim", "Cotton Blend"],
    "skirt": ["Cotton-Linen Blend", "Denim", "Crepe"],
    "t-shirt": ["100% Cotton", "Organic Cotton", "Cotton Blend"],
}


def classify_color(model, processor, device, image_path):
    image = Image.open(image_path).convert("RGB")
    image_inputs = processor(images=image, return_tensors="pt").to(device)

    text_prompts = [f"a photo of a {c} colored garment" for c in CANDIDATE_COLORS]
    text_inputs = processor(text=text_prompts, return_tensors="pt", padding=True).to(device)

    with torch.no_grad():
        img_feats = model.get_image_features(**image_inputs)
        if not torch.is_tensor(img_feats):
            img_feats = img_feats[0] if isinstance(img_feats, (tuple, list)) else img_feats.pooler_output
        img_feats = img_feats / img_feats.norm(p=2, dim=-1, keepdim=True)

        txt_feats = model.get_text_features(**text_inputs)
        if not torch.is_tensor(txt_feats):
            txt_feats = txt_feats[0] if isinstance(txt_feats, (tuple, list)) else txt_feats.pooler_output
        txt_feats = txt_feats / txt_feats.norm(p=2, dim=-1, keepdim=True)

    sims = (img_feats @ txt_feats.T)[0]
    best_idx = sims.argmax().item()
    return CANDIDATE_COLORS[best_idx].title()


def main():
    shutil.copy(PRODUCTS_CSV, BACKUP_CSV)
    print(f"backed up original csv to {BACKUP_CSV}")

    with open(PRODUCTS_CSV, newline="") as f:
        rows = list(csv.DictReader(f))
        fieldnames = list(rows[0].keys())

    print(f"loading {MODEL_NAME}...")
    model = CLIPModel.from_pretrained(MODEL_NAME)
    processor = CLIPProcessor.from_pretrained(MODEL_NAME)
    model.eval()
    device = "cuda" if torch.cuda.is_available() else "cpu"
    model.to(device)

    for i, row in enumerate(rows):
        img_path = os.path.join(IMAGES_DIR, row["image_file"])
        if not os.path.exists(img_path):
            print(f"  skipping {row['image_file']}, file missing")
            continue

        detected_color = classify_color(model, processor, device, img_path)
        old_color = row["color"]
        row["color"] = detected_color

        # keep material in the category's plausible set rather than fully
        # random - reuse the same row index so it's at least deterministic
        materials = MATERIAL_BY_CATEGORY.get(row["category"], ["Cotton Blend"])
        row["material"] = materials[i % len(materials)]

        # title had the old (often wrong) color baked in - rebuild it
        # title looked like "<adjective> <oldcolor> <label>", swap just the color token
        title_parts = row["title"].split(" ")
        if old_color.split(" ")[0] in row["title"]:
            # naive replace of the old color word(s) with the new one
            row["title"] = row["title"].replace(old_color, detected_color)
        else:
            row["title"] = f"{title_parts[0]} {detected_color} {' '.join(title_parts[2:])}"

        print(f"  [{i+1}/{len(rows)}] {row['image_file']}: {old_color} -> {detected_color}")

    with open(PRODUCTS_CSV, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"\ndone. rewrote {PRODUCTS_CSV}")
    print("next steps: re-run build_embeddings.py is NOT needed (images didn't change),")
    print("but you DO need to re-run seed_db.py so mongo picks up the corrected csv.")


if __name__ == "__main__":
    main()