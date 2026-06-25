# AuraStyle

Multimodal product search. Type a description, upload a photo, or both —
results are ranked by CLIP embedding similarity instead of keyword tags.

## How it works

1. Every product image in the catalog gets embedded once with CLIP and
   stored in MongoDB alongside the product info (`scripts/build_embeddings.py`
   + `seed_db.py`).
2. When someone searches, the text/image query gets embedded with the
   same CLIP model (`clip_engine.py`).
3. MongoDB's aggregation pipeline computes cosine similarity between the
   query vector and every product's stored vector, sorts, and returns
   the top matches (`search_engine.py`).

Text and image embeddings land in the same vector space with CLIP, so
"oversized rust jacket" and a photo of an oversized rust jacket pull back
roughly the same products — that's the whole trick.

## Setup

You need Python 3.10+ and a running MongoDB instance (local install or
a free Atlas cluster both work).

```bash
cd project
python -m venv venv
source venv/bin/activate      # venv\Scripts\activate on windows
pip install -r requirements.txt
```

If you're on Windows and pip can't find your python install, use the
full path the way you've had to before, e.g.:

```bash
C:\Users\Dell\AppData\Local\Python\bin\python.exe -m pip install -r requirements.txt
```

### 1. Set your Mongo connection string

```bash
export MONGO_URI="mongodb://localhost:27017"     # or your Atlas URI
```

(On Windows: `set MONGO_URI=...` or just add it to a `.env` and load it,
your call.)

### 2. Generate embeddings for the catalog

```bash
python scripts/build_embeddings.py
```

First run downloads the CLIP model (~600MB) from HuggingFace, so this
needs an actual internet connection. After that it's cached locally and
won't re-download. Takes under a minute on CPU for ~70 products.

### 3. Load everything into MongoDB

```bash
python seed_db.py
```

### 4. Run the app

```bash
python app.py
```

Visit `http://localhost:5000`.

## Re-seeding

If you add new product images: drop them in `static/product_images/`,
add a row to `data/products.csv`, then re-run steps 2 and 3.

## Project structure

```
project/
├── app.py                  flask routes
├── clip_engine.py          loads CLIP, embeds search queries
├── db.py                   mongo connection + catalog loader
├── search_engine.py        the similarity aggregation pipeline
├── seed_db.py              one-time/repeatable db seed script
├── scripts/
│   └── build_embeddings.py precomputes embeddings for the catalog
├── data/
│   ├── products.csv        catalog metadata
│   └── embeddings.json     generated, gitignored if you want
├── static/
│   ├── css/style.css
│   ├── js/search.js
│   ├── product_images/
│   └── uploads/            user-uploaded search images land here
└── templates/
    └── index.html
```

## Known limitations (worth saying out loud in a viva/demo)

- Similarity search does a full collection scan inside the aggregation
  pipeline — fine for a catalog of dozens to low hundreds of items, but
  it isn't an ANN index. At real e-commerce scale you'd want MongoDB
  Atlas Vector Search (or FAISS/Pinecone) instead of hand-rolled cosine
  similarity in `$addFields`.
- Voice search uses the browser's Web Speech API directly — works well
  in Chrome/Edge, inconsistent in Safari/Firefox. No server-side speech
  processing happens.
- The product catalog here is a small CC0 dataset
  (alexeygrigorev/clothing-dataset-small) with made-up prices/titles
  layered on top — swap in a real catalog by following the re-seeding
  steps above.
