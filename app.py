import os
import uuid

from flask import Flask, jsonify, render_template, request

import clip_engine
import search_engine
from db import products_col

app = Flask(__name__)

UPLOAD_DIR = os.path.join(app.root_path, "static", "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)

ALLOWED_EXT = {"png", "jpg", "jpeg", "webp"}


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXT


@app.route("/")
def home():
    # just show a handful of products on load so the grid isn't empty
    initial = list(products_col.find({}, {"embedding": 0, "_id": 0}).limit(24))
    return render_template("index.html", products=initial)


@app.route("/api/search", methods=["POST"])
def api_search():
    text_query = request.form.get("query", "").strip()
    category = request.form.get("category") or None
    max_price = request.form.get("max_price")
    season = request.form.get("season") or None

    image_file = request.files.get("image")
    image_path = None

    if image_file and image_file.filename and allowed_file(image_file.filename):
        ext = image_file.filename.rsplit(".", 1)[1].lower()
        saved_name = f"{uuid.uuid4().hex}.{ext}"
        image_path = os.path.join(UPLOAD_DIR, saved_name)
        image_file.save(image_path)

    if not text_query and not image_path:
        return jsonify({"error": "give me some text, an image, or both"}), 400

    try:
        query_vector = clip_engine.embed_query(text=text_query or None, image_path=image_path)
    except Exception as e:
        return jsonify({"error": f"embedding failed: {e}"}), 500

    filters = {"category": category, "season": season}
    if max_price:
        try:
            filters["max_price"] = int(max_price)
        except ValueError:
            pass

    results = search_engine.search(query_vector, filters=filters)

    # mongo ObjectId isn't json serializable, strip it
    for r in results:
        r.pop("_id", None)

    return jsonify({"results": results, "count": len(results)})


@app.route("/api/categories")
def api_categories():
    cats = products_col.distinct("category")
    return jsonify(sorted(cats))


if __name__ == "__main__":
    app.run(debug=True, port=5000)
