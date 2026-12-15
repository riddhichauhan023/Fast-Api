const ENV_API_URL = window.__ENV__ && window.__ENV__.VITE_API_URL
  ? window.__ENV__.VITE_API_URL.replace(/\/+$/, "")
  : "";

const DEFAULT_URLS = ENV_API_URL
  ? { authUrl: ENV_API_URL, categoryUrl: ENV_API_URL, productUrl: ENV_API_URL }
  : window.location.port === "3000" || window.location.port === "" || window.location.port === "80"
    ? { authUrl: "/api", categoryUrl: "/api", productUrl: "/api" }
    : { authUrl: "http://localhost:8000", categoryUrl: "http://localhost:8001", productUrl: "http://localhost:8002" };

function loadUrls() {
  try {
    const saved = JSON.parse(localStorage.getItem("ecom_urls") || "null");
    return saved ? { ...DEFAULT_URLS, ...saved } : { ...DEFAULT_URLS };
  } catch {
    return { ...DEFAULT_URLS };
  }
}

let urls = loadUrls();
let token = localStorage.getItem("ecom_token") || "";
let currentUser = JSON.parse(localStorage.getItem("ecom_user") || "null");
let categoriesCache = [];

function showToast(msg, ok = true) {
  const el = document.getElementById("toast");
  el.textContent = msg;
  el.className = `toast ${ok ? "ok" : "err"}`;
  clearTimeout(showToast._t);
  showToast._t = setTimeout(() => el.classList.add("hidden"), 4500);
}

async function apiFetch(url, options = {}) {
  const headers = { "Content-Type": "application/json", ...(options.headers || {}) };
  if (token) headers["Authorization"] = `Bearer ${token}`;
  const res = await fetch(url, { ...options, headers });
  const body = await res.json().catch(() => ({}));
  if (!res.ok || body.success === false) {
    throw new Error(body.errors || body.detail || `Request failed (${res.status})`);
  }
  return body;
}

function renderSession() {
  const label = document.getElementById("session-label");
  const logoutBtn = document.getElementById("logout-btn");
  const profileCard = document.getElementById("user-profile-card");
  const profileJson = document.getElementById("user-profile-json");

  if (token && currentUser) {
    label.textContent = `${currentUser.username} (${currentUser.email})`;
    logoutBtn.classList.remove("hidden");
    profileCard.classList.remove("hidden");
    profileJson.textContent = JSON.stringify(currentUser, null, 2);
  } else {
    label.textContent = "Not signed in";
    logoutBtn.classList.add("hidden");
    profileCard.classList.add("hidden");
  }
}

async function checkHealth() {
  const checks = [
    { id: "status-auth", label: "Auth", url: `${urls.authUrl}/auth/health`.replace("/api/auth/health", "/api/health/auth") },
    { id: "status-category", label: "Category", url: `${urls.categoryUrl}/health` },
    { id: "status-product", label: "Product", url: `${urls.productUrl}/health` },
  ];
  if (urls.authUrl !== "/api") {
    checks[0].url = `${urls.authUrl}/health`;
  } else {
    checks[1].url = "/api/health/category";
    checks[2].url = "/api/health/product";
  }

  await Promise.all(checks.map(async ({ id, label, url }) => {
    const el = document.getElementById(id);
    try {
      const res = await fetch(url);
      el.textContent = `${label}: ${res.ok ? "online" : "error"}`;
      el.className = `status-pill ${res.ok ? "ok" : "err"}`;
    } catch {
      el.textContent = `${label}: offline`;
      el.className = "status-pill err";
    }
  }));
}

async function loadCategories() {
  try {
    const body = await apiFetch(`${urls.categoryUrl}/product-categories`);
    categoriesCache = body.data?.categories || [];
    renderCategories();
    populateCategorySelects();
  } catch (err) {
    showToast(`Categories: ${err.message}`, false);
  }
}

function renderCategories() {
  const list = document.getElementById("categories-list");
  if (!categoriesCache.length) {
    list.innerHTML = `<p class="muted">No categories yet.</p>`;
    return;
  }
  list.innerHTML = categoriesCache.map((c) => `
    <div class="list-item">
      <div>
        <strong>${escapeHtml(c.category_name)}</strong>
        <div class="muted">ID: ${escapeHtml(c.id)}</div>
      </div>
      <div class="actions">
        <button class="btn btn-secondary btn-sm" onclick="editCategory('${c.id}')">Edit</button>
        <button class="btn btn-danger btn-sm" onclick="deleteCategory('${c.id}')">Delete</button>
      </div>
    </div>
  `).join("");
}

function populateCategorySelects() {
  const formSelect = document.getElementById("product-category-select");
  const filterSelect = document.getElementById("filter-category-select");
  const options = categoriesCache.map((c) => `<option value="${c.id}">${escapeHtml(c.category_name)}</option>`).join("");
  const currentFilter = filterSelect.value;
  formSelect.innerHTML = `<option value="">-- No Category --</option>${options}`;
  filterSelect.innerHTML = `<option value="">All Categories</option>${options}`;
  filterSelect.value = currentFilter;
}

window.editCategory = function (id) {
  const cat = categoriesCache.find((c) => c.id === id);
  if (!cat) return;
  const form = document.getElementById("category-form");
  form.elements.id.value = cat.id;
  form.elements.category_name.value = cat.category_name;
  document.getElementById("category-form-title").textContent = "Edit Category";
  document.getElementById("category-cancel-btn").classList.remove("hidden");
};

window.deleteCategory = async function (id) {
  try {
    await apiFetch(`${urls.categoryUrl}/product-categories/${id}`, { method: "DELETE" });
    showToast("Category deleted");
    await loadCategories();
  } catch (err) {
    showToast(err.message, false);
  }
};

async function loadProducts() {
  try {
    const filterId = document.getElementById("filter-category-select").value;
    const qs = filterId ? `?category_id=${encodeURIComponent(filterId)}` : "";
    const body = await apiFetch(`${urls.productUrl}/products${qs}`);
    renderProducts(body.data?.products || []);
  } catch (err) {
    showToast(`Products: ${err.message}`, false);
  }
}

let productsCache = [];
function renderProducts(products) {
  productsCache = products;
  const container = document.getElementById("products-list");
  if (!products.length) {
    container.innerHTML = `<p class="muted">No products found.</p>`;
    return;
  }
  const catMap = Object.fromEntries(categoriesCache.map((c) => [c.id, c.category_name]));
  container.innerHTML = products.map((p) => `
    <div class="product-card">
      ${p.image ? `<img src="${escapeHtml(p.image)}" alt="${escapeHtml(p.product_name)}" />` : ""}
      <div>
        <div class="product-title">${escapeHtml(p.product_name)}</div>
        <div class="muted">${escapeHtml(catMap[p.category_id] || "Uncategorized")}</div>
        <div class="price">${escapeHtml(p.currency || "USD")} ${Number(p.price).toFixed(2)}</div>
        <div class="muted">Qty: ${p.qty ?? 0}${p.weight != null ? ` &bull; Weight: ${p.weight}` : ""}</div>
        ${p.description ? `<p class="muted">${escapeHtml(p.description)}</p>` : ""}
      </div>
      <div class="actions">
        <button class="btn btn-secondary btn-sm" onclick="editProduct('${p.id}')">Edit</button>
        <button class="btn btn-danger btn-sm" onclick="deleteProduct('${p.id}')">Delete</button>
      </div>
    </div>
  `).join("");
}

window.editProduct = function (id) {
  const p = productsCache.find((item) => item.id === id);
  if (!p) return;
  const form = document.getElementById("product-form");
  form.elements.id.value = p.id;
  form.elements.product_name.value = p.product_name || "";
  form.elements.category_id.value = p.category_id || "";
  form.elements.image.value = p.image || "";
  form.elements.price.value = p.price ?? "";
  form.elements.currency.value = p.currency || "USD";
  form.elements.qty.value = p.qty ?? 0;
  form.elements.weight.value = p.weight ?? "";
  form.elements.description.value = p.description || "";
  document.getElementById("product-form-title").textContent = "Edit Product";
  document.getElementById("product-cancel-btn").classList.remove("hidden");
};

window.deleteProduct = async function (id) {
  try {
    await apiFetch(`${urls.productUrl}/products/${id}`, { method: "DELETE" });
    showToast("Product deleted");
    await loadProducts();
  } catch (err) {
    showToast(err.message, false);
  }
};

function escapeHtml(str) {
  return String(str ?? "").replace(/[&<>"']/g, (m) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[m]));
}

// Tabs
document.querySelectorAll(".tab").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".tab").forEach((t) => t.classList.remove("active"));
    document.querySelectorAll(".panel").forEach((p) => p.classList.remove("active"));
    btn.classList.add("active");
    document.getElementById(`tab-${btn.dataset.tab}`).classList.add("active");
  });
});

// Auth Forms
document.getElementById("register-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const data = Object.fromEntries(new FormData(e.target).entries());
  try {
    const body = await apiFetch(`${urls.authUrl}/auth/register`, { method: "POST", body: JSON.stringify(data) });
    showToast(body.message || "User registered successfully");
    e.target.reset();
  } catch (err) {
    showToast(err.message, false);
  }
});

document.getElementById("login-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const form = new FormData(e.target);
  const identifier = form.get("identifier").trim();
  const payload = identifier.includes("@")
    ? { email: identifier, password: form.get("password") }
    : { username: identifier, password: form.get("password") };

  try {
    const body = await apiFetch(`${urls.authUrl}/auth/login`, { method: "POST", body: JSON.stringify(payload) });
    token = body.data.access_token;
    currentUser = body.data.user;
    localStorage.setItem("ecom_token", token);
    localStorage.setItem("ecom_user", JSON.stringify(currentUser));
    renderSession();
    showToast("Logged in successfully");
    e.target.reset();
  } catch (err) {
    showToast(err.message, false);
  }
});

document.getElementById("google-login-btn").addEventListener("click", () => {
  window.location.href = `${urls.authUrl}/auth/google/login`;
});

document.getElementById("logout-btn").addEventListener("click", () => {
  token = "";
  currentUser = null;
  localStorage.removeItem("ecom_token");
  localStorage.removeItem("ecom_user");
  renderSession();
  showToast("Logged out");
});

// Category Form
document.getElementById("category-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const data = Object.fromEntries(new FormData(e.target).entries());
  const id = data.id;
  try {
    if (id) {
      await apiFetch(`${urls.categoryUrl}/product-categories/${id}`, {
        method: "PUT",
        body: JSON.stringify({ category_name: data.category_name }),
      });
      showToast("Category updated");
    } else {
      await apiFetch(`${urls.categoryUrl}/product-categories`, {
        method: "POST",
        body: JSON.stringify({ category_name: data.category_name }),
      });
      showToast("Category created");
    }
    e.target.reset();
    e.target.elements.id.value = "";
    document.getElementById("category-form-title").textContent = "New Category";
    document.getElementById("category-cancel-btn").classList.add("hidden");
    await loadCategories();
  } catch (err) {
    showToast(err.message, false);
  }
});

document.getElementById("category-cancel-btn").addEventListener("click", () => {
  const form = document.getElementById("category-form");
  form.reset();
  form.elements.id.value = "";
  document.getElementById("category-form-title").textContent = "New Category";
  document.getElementById("category-cancel-btn").classList.add("hidden");
});

// Product Form
document.getElementById("product-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const raw = Object.fromEntries(new FormData(e.target).entries());
  const payload = {
    product_name: raw.product_name,
    category_id: raw.category_id || null,
    image: raw.image || null,
    price: Number(raw.price),
    currency: raw.currency || "USD",
    qty: raw.qty === "" ? 0 : Number(raw.qty),
    weight: raw.weight === "" ? null : Number(raw.weight),
    description: raw.description || null,
  };
  try {
    if (raw.id) {
      await apiFetch(`${urls.productUrl}/products/${raw.id}`, { method: "PUT", body: JSON.stringify(payload) });
      showToast("Product updated");
    } else {
      await apiFetch(`${urls.productUrl}/products`, { method: "POST", body: JSON.stringify(payload) });
      showToast("Product created");
    }
    e.target.reset();
    e.target.elements.id.value = "";
    document.getElementById("product-form-title").textContent = "New Product";
    document.getElementById("product-cancel-btn").classList.add("hidden");
    await loadProducts();
  } catch (err) {
    showToast(err.message, false);
  }
});

document.getElementById("product-cancel-btn").addEventListener("click", () => {
  const form = document.getElementById("product-form");
  form.reset();
  form.elements.id.value = "";
  document.getElementById("product-form-title").textContent = "New Product";
  document.getElementById("product-cancel-btn").classList.add("hidden");
});

document.getElementById("refresh-categories-btn").addEventListener("click", loadCategories);
document.getElementById("refresh-products-btn").addEventListener("click", loadProducts);
document.getElementById("filter-category-select").addEventListener("change", loadProducts);

// Settings
function syncSettingsInputs() {
  document.getElementById("auth-url-input").value = urls.authUrl;
  document.getElementById("category-url-input").value = urls.categoryUrl;
  document.getElementById("product-url-input").value = urls.productUrl;
}

document.getElementById("settings-form").addEventListener("submit", (e) => {
  e.preventDefault();
  const data = Object.fromEntries(new FormData(e.target).entries());
  urls = {
    authUrl: data.authUrl.replace(/\/+$/, ""),
    categoryUrl: data.categoryUrl.replace(/\/+$/, ""),
    productUrl: data.productUrl.replace(/\/+$/, ""),
  };
  localStorage.setItem("ecom_urls", JSON.stringify(urls));
  showToast("API URLs saved");
  checkHealth();
  loadCategories();
  loadProducts();
});

document.getElementById("reset-urls-btn").addEventListener("click", () => {
  localStorage.removeItem("ecom_urls");
  urls = { ...DEFAULT_URLS };
  syncSettingsInputs();
  showToast("Reset to default URLs");
  checkHealth();
});

async function detectApiMode() {
  if (localStorage.getItem("ecom_urls") || urls.authUrl !== "/api") return;
  const isLocal = window.location.hostname === "localhost" || window.location.hostname === "127.0.0.1";
  if (!isLocal) return;
  try {
    const res = await fetch("/api/health/auth");
    if (!res.ok) throw new Error("no proxy");
  } catch {
    urls = { authUrl: "http://localhost:8000", categoryUrl: "http://localhost:8001", productUrl: "http://localhost:8002" };
    syncSettingsInputs();
  }
}

// Init
syncSettingsInputs();
renderSession();
detectApiMode().then(() => {
  checkHealth();
  loadCategories().then(loadProducts);
});
