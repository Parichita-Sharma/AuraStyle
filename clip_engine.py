"""
Thin wrapper around the CLIP model for turning a search query (text,
image, or both) into a vector we can compare against the precomputed
product embeddings.

Loaded once at app startup (see app.py) - loading the model takes a
couple seconds so we don't want to do it per-request.
"""

import torch
from PIL import Image
from transformers import CLIPModel, CLIPProcessor

MODEL_NAME = "openai/clip-vit-base-patch32"

_model = None
_processor = None
_device = "cuda" if torch.cuda.is_available() else "cpu"


def load_model():
    global _model, _processor
    if _model is None:
        _model = CLIPModel.from_pretrained(MODEL_NAME)
        _model.eval()
        _model.to(_device)
        _processor = CLIPProcessor.from_pretrained(MODEL_NAME)
    return _model, _processor


def embed_text(text):
    model, processor = load_model()
    inputs = processor(text=[text], return_tensors="pt", padding=True, truncation=True).to(_device)
    with torch.no_grad():
        feats = model.get_text_features(**inputs)
        if not torch.is_tensor(feats):
            feats = feats[0] if isinstance(feats, (tuple, list)) else feats.pooler_output
        feats = feats / feats.norm(p=2, dim=-1, keepdim=True)
    return feats[0].cpu().tolist()


def embed_image(image_path):
    model, processor = load_model()
    image = Image.open(image_path).convert("RGB")
    inputs = processor(images=image, return_tensors="pt").to(_device)
    with torch.no_grad():
        feats = model.get_image_features(**inputs)
        if not torch.is_tensor(feats):
            feats = feats[0] if isinstance(feats, (tuple, list)) else feats.pooler_output
        feats = feats / feats.norm(p=2, dim=-1, keepdim=True)
    return feats[0].cpu().tolist()


def embed_query(text=None, image_path=None, text_weight=0.5):
    """
    Builds a single query vector from text and/or image input.

    If both are given, blends them - text_weight controls how much the
    text side counts (0.5 = equal blend). CLIP puts text and image
    embeddings in the same space so averaging them actually works
    reasonably well in practice, this is the same trick used in a few
    multimodal search writeups.
    """
    if text and image_path:
        t = torch.tensor(embed_text(text))
        i = torch.tensor(embed_image(image_path))
        combined = text_weight * t + (1 - text_weight) * i
        combined = combined / combined.norm(p=2)
        return combined.tolist()

    if text:
        return embed_text(text)

    if image_path:
        return embed_image(image_path)

    raise ValueError("embed_query needs at least text or image_path")
