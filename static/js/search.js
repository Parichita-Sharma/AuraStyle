const form = document.getElementById("search-form");
const textInput = document.getElementById("text-query");
const micBtn = document.getElementById("mic-btn");
const imageInput = document.getElementById("image-upload");
const previewRow = document.getElementById("image-preview-row");
const previewImg = document.getElementById("image-preview");
const previewName = document.getElementById("image-preview-name");
const removeImageBtn = document.getElementById("remove-image");
const listeningIndicator = document.getElementById("listening-indicator");

const grid = document.getElementById("grid");
const resultsCount = document.getElementById("results-count");
const resultsLabel = document.getElementById("results-label");
const emptyState = document.getElementById("empty-state");

const categorySelect = document.getElementById("filter-category");
const seasonSelect = document.getElementById("filter-season");
const priceInput = document.getElementById("filter-price");

const modalOverlay = document.getElementById("modal-overlay");
const modalClose = document.getElementById("modal-close");
const modalImage = document.getElementById("modal-image");
const modalCategory = document.getElementById("modal-category");
const modalTitle = document.getElementById("modal-title");
const modalPrice = document.getElementById("modal-price");
const modalColor = document.getElementById("modal-color");
const modalMaterial = document.getElementById("modal-material");
const modalSeason = document.getElementById("modal-season");
const modalSizes = document.getElementById("modal-sizes");
const modalRatingStars = document.getElementById("modal-rating-stars");
const modalRatingText = document.getElementById("modal-rating-text");
const modalAddToBag = document.getElementById("modal-add-to-bag");
const reviewsList = document.getElementById("reviews-list");

const bagBtn = document.getElementById("bag-btn");
const bagCount = document.getElementById("bag-count");

// keyed by product_id -> full product object, so the modal can look
// up details for both server-rendered cards and freshly searched ones
// without firing another request
const productCache = {};

// bag is intentionally just in-memory for this demo - resets on page
// reload. a real cart would need a backend session or user account,
// which is out of scope here (brief just asked for the add-to-bag
// interaction, not real checkout)
let bagItems = [];
let currentModalProduct = null;

let pendingImageFile = null;

// ---------- product detail modal ----------

function renderStars(rating) {
  const rounded = Math.round(rating * 2) / 2; // nearest half star
  const full = Math.floor(rounded);
  const half = rounded - full === 0.5;
  const empty = 5 - full - (half ? 1 : 0);
  return "★".repeat(full) + (half ? "⯨" : "") + "☆".repeat(empty);
}

function openModal(product) {
  currentModalProduct = product;

  modalImage.src = `/static/product_images/${product.image_file}`;
  modalImage.alt = product.title;
  modalCategory.textContent = product.category;
  modalTitle.textContent = product.title;
  modalPrice.textContent = `₹${Number(product.price_inr).toLocaleString("en-IN")}`;
  modalColor.textContent = product.color;
  modalMaterial.textContent = product.material;
  modalSeason.textContent = product.season;

  const sizes = Array.isArray(product.sizes) ? product.sizes : String(product.sizes).split(";");
  modalSizes.textContent = sizes.join(", ");

  // reset add-to-bag button in case this product was already added in
  // a previous modal open
  modalAddToBag.textContent = "Add to Bag";
  modalAddToBag.classList.remove("added");

  modalOverlay.classList.remove("hidden");
  document.body.style.overflow = "hidden"; // stop background scroll while modal's open

  loadReviews(product.product_id);
}

function closeModal() {
  modalOverlay.classList.add("hidden");
  document.body.style.overflow = "";
  currentModalProduct = null;
}

async function loadReviews(productId) {
  reviewsList.innerHTML = `<p class="reviews-loading">loading reviews…</p>`;
  modalRatingStars.textContent = "";
  modalRatingText.textContent = "";

  let data;
  try {
    const res = await fetch(`/api/reviews/${productId}`);
    data = await res.json();
  } catch (err) {
    reviewsList.innerHTML = `<p class="reviews-loading">couldn't load reviews</p>`;
    return;
  }

  if (!data.count) {
    modalRatingText.textContent = "No reviews yet";
    reviewsList.innerHTML = `<p class="reviews-loading">Be the first to review this piece.</p>`;
    return;
  }

  modalRatingStars.textContent = renderStars(data.average_rating);
  modalRatingText.textContent = `${data.average_rating} · ${data.count} review${data.count === 1 ? "" : "s"}`;

  reviewsList.innerHTML = data.reviews.map((r) => `
    <div class="review-item">
      <div class="review-top-row">
        <span class="review-stars">${renderStars(r.rating)}</span>
        <span class="review-date">${r.date}</span>
      </div>
      <p class="review-name-row">${r.reviewer_name}${r.verified_purchase ? ' <span class="review-verified">· verified purchase</span>' : ""}</p>
      <p class="review-text">${r.text}</p>
    </div>
  `).join("");
}

modalClose.addEventListener("click", closeModal);

modalOverlay.addEventListener("click", (e) => {
  if (e.target === modalOverlay) closeModal(); // click on the dark backdrop, not the card itself
});

document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && !modalOverlay.classList.contains("hidden")) closeModal();
});

// clicking any card (event delegation - works for cards added later by search too)
grid.addEventListener("click", (e) => {
  const card = e.target.closest(".card");
  if (!card) return;

  const pid = card.dataset.pid;
  const product = productCache[pid];
  if (product) openModal(product);
});

// seed the cache with whatever was server-rendered on page load
document.querySelectorAll(".card[data-product]").forEach((card) => {
  try {
    const product = JSON.parse(card.getAttribute("data-product"));
    productCache[card.dataset.pid] = product;
  } catch (err) {
    console.warn("couldn't parse product data for card", card.dataset.pid);
  }
});

// ---------- shopping bag (ui only, no persistence/checkout) ----------

function updateBagCount() {
  if (bagItems.length === 0) {
    bagCount.classList.add("hidden");
  } else {
    bagCount.classList.remove("hidden");
    bagCount.textContent = bagItems.length;
  }
}

modalAddToBag.addEventListener("click", () => {
  if (!currentModalProduct) return;

  bagItems.push(currentModalProduct);
  updateBagCount();

  modalAddToBag.textContent = "Added ✓";
  modalAddToBag.classList.add("added");
});

bagBtn.addEventListener("click", () => {
  if (bagItems.length === 0) {
    alert("Your bag is empty.");
    return;
  }
  const total = bagItems.reduce((sum, p) => sum + Number(p.price_inr), 0);
  const lines = bagItems.map((p) => `• ${p.title} — ₹${Number(p.price_inr).toLocaleString("en-IN")}`);
  alert(`In your bag (${bagItems.length}):\n\n${lines.join("\n")}\n\nTotal: ₹${total.toLocaleString("en-IN")}`);
});

// ---------- populate category dropdown from the api ----------

fetch("/api/categories")
  .then((res) => res.json())
  .then((cats) => {
    cats.forEach((c) => {
      const opt = document.createElement("option");
      opt.value = c;
      opt.textContent = c;
      categorySelect.appendChild(opt);
    });
  })
  .catch(() => {
    // not the end of the world if this fails, filters just stay empty
  });

// ---------- image upload preview ----------

imageInput.addEventListener("change", () => {
  const file = imageInput.files[0];
  if (!file) return;

  pendingImageFile = file;
  previewImg.src = URL.createObjectURL(file);
  previewName.textContent = file.name;
  previewRow.classList.remove("hidden");
});

removeImageBtn.addEventListener("click", () => {
  pendingImageFile = null;
  imageInput.value = "";
  previewRow.classList.add("hidden");
});

// ---------- voice search ----------
// web speech api - only really works well on chrome/edge, safari support
// is patchy. if it's not available we just hide the mic instead of
// throwing errors at the user

const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;

if (!SpeechRecognition) {
  micBtn.style.display = "none";
} else {
  const recognition = new SpeechRecognition();
  recognition.lang = "en-IN";
  recognition.interimResults = false;
  recognition.maxAlternatives = 1;

  let isListening = false;

  micBtn.addEventListener("click", () => {
    if (isListening) {
      recognition.stop();
      return;
    }
    recognition.start();
  });

  recognition.addEventListener("start", () => {
    isListening = true;
    micBtn.classList.add("active");
    listeningIndicator.classList.remove("hidden");
  });

  recognition.addEventListener("end", () => {
    isListening = false;
    micBtn.classList.remove("active");
    listeningIndicator.classList.add("hidden");
  });

  recognition.addEventListener("result", (event) => {
    const transcript = event.results[0][0].transcript;
    textInput.value = transcript;
  });

  recognition.addEventListener("error", (event) => {
    console.warn("speech recognition error:", event.error);
  });
}

// ---------- search submit ----------

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  await runSearch();
});

async function runSearch() {
  const query = textInput.value.trim();

  if (!query && !pendingImageFile) {
    resultsLabel.textContent = "type something or upload a photo first";
    return;
  }

  const formData = new FormData();
  formData.append("query", query);
  if (categorySelect.value) formData.append("category", categorySelect.value);
  if (seasonSelect.value) formData.append("season", seasonSelect.value);
  if (priceInput.value) formData.append("max_price", priceInput.value);
  if (pendingImageFile) formData.append("image", pendingImageFile);

  resultsLabel.textContent = "searching…";

  let response;
  try {
    response = await fetch("/api/search", { method: "POST", body: formData });
  } catch (err) {
    resultsLabel.textContent = "couldn't reach the server, try again";
    return;
  }

  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    resultsLabel.textContent = body.error || "search failed";
    return;
  }

  const data = await response.json();
  renderResults(data.results);
}

function renderResults(results) {
  grid.innerHTML = "";

  if (!results || results.length === 0) {
    emptyState.classList.remove("hidden");
    resultsCount.textContent = "0 pieces";
    resultsLabel.textContent = "no close matches";
    return;
  }

  emptyState.classList.add("hidden");
  resultsCount.textContent = `${results.length} pieces`;
  resultsLabel.textContent = "closest matches first";

  const maxScore = results[0].similarity;

  results.forEach((p) => {
    const card = document.createElement("article");
    card.className = "card";
    card.dataset.pid = p.product_id;
    productCache[p.product_id] = p;

    // similarity glow - normalize against the top result so the best
    // match in this particular search always reads as fully lit up
    const relative = maxScore > 0 ? p.similarity / maxScore : 0;
    if (relative > 0.92) {
      card.classList.add("is-match");
      card.style.borderColor = `rgba(201, 162, 138, ${relative.toFixed(2)})`;
    }

    card.innerHTML = `
      <div class="card-image-wrap">
        <img src="/static/product_images/${p.image_file}" alt="${p.title}" loading="lazy">
      </div>
      <div class="card-body">
        <p class="card-category">${p.category}</p>
        <h3 class="card-title">${p.title}</h3>
        <p class="card-meta">${p.color} · ${p.material}</p>
        <p class="card-price">₹${Number(p.price_inr).toLocaleString("en-IN")}</p>
      </div>
    `;

    grid.appendChild(card);
  });
}