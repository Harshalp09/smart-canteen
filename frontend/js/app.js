const API = "";
let token = sessionStorage.getItem("sc_token") || "";
let currentUser = null;
let currentView = "customer";
let foods = [];
let cart = [];
let loyaltyRate = 0;
let socket = null;
let reconnectTimer = null;
let chefProfileId = null;

const roleView = { customer: "customer", admin: "admin", chef: "chef", staff: "staff" };
const viewTitle = {
  customer: "Good afternoon, welcome back ✦",
  admin: "Your canteen, in control",
  chef: "Kitchen command centre",
  staff: "Service with a smile",
};

function toast(message) {
  const el = document.getElementById("toast");
  if (!el) return;
  el.textContent = message;
  el.classList.add("show");
  setTimeout(() => el.classList.remove("show"), 2800);
}

function showAuth(message = "") {
  document.getElementById("auth-screen").classList.remove("hidden");
  document.getElementById("auth-error").textContent = message;
  document.querySelector(".app-shell").classList.add("locked");
  closeSocket();
}

function hideAuth() {
  document.getElementById("auth-screen").classList.add("hidden");
  document.querySelector(".app-shell").classList.remove("locked");
  document.getElementById("auth-error").textContent = "";
}

function logout(message = "You have been signed out.") {
  token = "";
  currentUser = null;
  sessionStorage.removeItem("sc_token");
  sessionStorage.removeItem("sc_user");
  fetch("/api/auth/logout", { method: "POST" }).catch(() => {});
  closeSocket();
  showAuth(message);
}

async function api(path, options = {}) {
  const headers = { "Content-Type": "application/json", ...(options.headers || {}) };
  if (token) headers.Authorization = `Bearer ${token}`;
  let response = await fetch(API + path, { ...options, headers, credentials: "same-origin" });
  if (response.status === 401 && token && !path.startsWith("/api/auth/")) {
    const refreshed = await fetch("/api/auth/refresh", { method: "POST", credentials: "same-origin" });
    if (refreshed.ok) {
      const session = await refreshed.json(); token = session.access_token; sessionStorage.setItem("sc_token", token);
      headers.Authorization = `Bearer ${token}`;
      response = await fetch(API + path, { ...options, headers, credentials: "same-origin" });
    }
  }
  let data = {};
  try { data = await response.json(); } catch {}
  if (!response.ok) {
    if (response.status === 401 && !path.startsWith("/api/auth/")) logout("Your session expired. Please sign in again.");
    throw new Error(data.detail || `Request failed (${response.status})`);
  }
  return data;
}

function switchAuthMode(register) {
  document.getElementById("login-form").hidden = register;
  document.getElementById("register-form").hidden = !register;
  document.getElementById("auth-heading").textContent = register ? "Create your customer account" : "Sign in to your workspace";
  document.getElementById("auth-switch-label").textContent = register ? "Already registered?" : "New customer?";
  document.getElementById("auth-switch").textContent = register ? "Sign in" : "Create an account";
  document.getElementById("auth-error").textContent = "";
}

document.getElementById("auth-switch").addEventListener("click", () => {
  // Toggle to the opposite form. When register is hidden, show registration.
  switchAuthMode(document.getElementById("register-form").hidden);
});

document.getElementById("login-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const button = event.currentTarget.querySelector("button[type=submit]");
  button.disabled = true;
  try {
    const result = await fetchAuth("/api/auth/login", {
      email: document.getElementById("login-email").value.trim(),
      password: document.getElementById("login-password").value,
    });
    await establishSession(result);
  } catch (error) {
    document.getElementById("auth-error").textContent = error.message;
  } finally { button.disabled = false; }
});

document.getElementById("register-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const button = event.currentTarget.querySelector("button[type=submit]");
  button.disabled = true;
  try {
    // Registration already creates the customer session and returns its access token.
    const result = await fetchAuth("/api/auth/register", {
      name: document.getElementById("register-name").value.trim(),
      email: document.getElementById("register-email").value.trim(),
      password: document.getElementById("register-password").value,
    });
    await establishSession(result);
  } catch (error) {
    document.getElementById("auth-error").textContent = error.message;
  } finally { button.disabled = false; }
});

async function fetchAuth(path, body) {
  const response = await fetch(path, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = Array.isArray(data.detail)
      ? data.detail.map(item => `${(item.loc || []).slice(-1)[0] || "Field"}: ${item.msg || "Invalid value"}`).join("; ")
      : data.detail;
    throw new Error(detail || `Authentication failed (${response.status})`);
  }
  return data;
}

async function establishSession(result) {
  token = result.access_token;
  sessionStorage.setItem("sc_token", token);
  currentUser = result.user || await api("/api/auth/me");
  sessionStorage.setItem("sc_user", JSON.stringify(currentUser));
  if (!roleView[currentUser.role]) {
    logout("This account has no dashboard role assigned. Contact the administrator.");
    return;
  }
  hideAuth();
  applyRole();
  await loadMenu();
  if (currentUser.role === "customer") await loadCustomerOrders();
  if (currentUser.role === "chef") await loadChefProfile();
  connectRealtime();
  toast(`Signed in as ${currentUser.role}.`);
}

function applyRole() {
  const allowedView = roleView[currentUser.role];
  document.querySelectorAll("[data-view]").forEach((element) => {
    element.hidden = element.dataset.view !== allowedView;
  });
  document.getElementById("profile-name").textContent = currentUser.name;
  document.getElementById("profile-role").textContent = currentUser.role.toUpperCase();
  document.querySelector(".avatar").textContent = currentUser.name.split(/\s+/).map(x => x[0]).slice(0, 2).join("").toUpperCase();
  document.getElementById("cart-drawer").style.display = currentUser.role === "customer" ? "flex" : "none";
  document.getElementById("cart-fab").style.display = currentUser.role === "customer" ? "block" : "none";
  document.getElementById("global-search").closest("label").style.display = currentUser.role === "customer" ? "flex" : "none";
  setView(allowedView);
}

function setView(view) {
  if (!currentUser || roleView[currentUser.role] !== view) {
    toast("Access denied: this dashboard is not assigned to your account.");
    return;
  }
  currentView = view;
  document.querySelectorAll(".view").forEach(section => section.classList.toggle("active", section.id === `${view}-view`));
  document.querySelectorAll(".nav-item").forEach(item => item.classList.toggle("active", item.dataset.view === view));
  document.getElementById("page-title").textContent = viewTitle[view];
  if (view === "admin") loadAdmin();
  if (view === "chef") renderKitchen();
  if (view === "staff") renderStaff();
  if (view === "customer") { loadMenu(); loadCustomerOrders(); }
}

document.querySelectorAll(".nav-item").forEach(button => button.addEventListener("click", () => setView(button.dataset.view)));
document.getElementById("logout-btn").addEventListener("click", () => logout());

function connectRealtime() {
  closeSocket();
  if (!token) return;
  const scheme = location.protocol === "https:" ? "wss:" : "ws:";
  socket = new WebSocket(`${scheme}//${location.host}/ws?token=${encodeURIComponent(token)}`);
  socket.onopen = () => {
    const state = document.getElementById("connection-state");
    state.textContent = "● LIVE";
    state.className = "connection-state online";
  };
  socket.onmessage = async (message) => {
    let event;
    try { event = JSON.parse(message.data); } catch { return; }
    if (event.type === "connected") return;
    if (event.type === "order.created" || event.type === "order.updated") {
      const order = event.order || {};
      toast(`Order ${order.token || `#${order.id}`} is now ${order.status || "updated"}.`);
      if (currentView === "customer") await loadCustomerOrders();
      if (currentView === "chef") await renderKitchen();
      if (currentView === "staff") await renderStaff();
      if (currentView === "admin") await loadAdmin();
    }
    if (event.type === "chef.attendance.updated" && currentView === "customer") await loadMenu();
  };
  socket.onclose = () => {
    const state = document.getElementById("connection-state");
    state.textContent = "● Reconnecting";
    state.className = "connection-state offline";
    if (token && !reconnectTimer) reconnectTimer = setTimeout(() => { reconnectTimer = null; connectRealtime(); }, 2500);
  };
  socket.onerror = () => { try { socket.close(); } catch {} };
}

function closeSocket() {
  if (reconnectTimer) { clearTimeout(reconnectTimer); reconnectTimer = null; }
  if (socket) { socket.onclose = null; socket.close(); socket = null; }
  const state = document.getElementById("connection-state");
  if (state) { state.textContent = "● Offline"; state.className = "connection-state offline"; }
}

function escapeHtml(value = "") {
  return String(value).replace(/[&<>"']/g, character => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[character]));
}

async function loadMenu() {
  try {
    foods = await api("/api/menu");
    foods = foods.map(food => ({ ...food, emoji: ({ "Paneer Biryani": "🍛", "Masala Dosa": "🥞", "Veg Burger": "🍔", "Cold Coffee": "🥤", "Hakka Noodles": "🍜", "Gulab Jamun": "🍮", "Idli Sambar": "🥣", "Fresh Lime Soda": "🍋" })[food.name] || "🍽️" }));
    renderFoods();
    renderRecommendations();
  } catch (error) {
    foods = [];
    renderFoods();
    toast(`Could not load menu: ${error.message}`);
  }
}

function renderFoods(list = foods) {
  const grid = document.getElementById("food-grid");
  if (!grid) return;
  grid.innerHTML = list.length ? list.map(food => `
    <article class="food-card"><div class="food-image">${food.image_url ? `<img src="${escapeHtml(food.image_url)}" alt="${escapeHtml(food.name)}" onerror="this.remove()">` : food.emoji}
    ${food.is_trending ? '<span class="food-tag">✦ TRENDING</span>' : ""}</div>
    <div class="food-info"><h3>${escapeHtml(food.name)}</h3><p>${escapeHtml(food.description || "Freshly prepared in our kitchen")}</p>
    <div class="food-meta"><strong>₹${Number(food.price).toFixed(0)}</strong><button aria-label="Add ${escapeHtml(food.name)} to cart" data-add="${food.id}">+</button></div></div></article>`).join("") : '<div class="panel">No dishes are currently available.</div>';
  grid.querySelectorAll("[data-add]").forEach(button => button.addEventListener("click", () => addToCart(Number(button.dataset.add))));
}

document.querySelectorAll("[data-category]").forEach(button => button.addEventListener("click", () => {
  document.querySelectorAll("[data-category]").forEach(item => item.classList.remove("selected"));
  button.classList.add("selected");
  const category = button.dataset.category;
  renderFoods(category === "All" ? foods : foods.filter(food => food.category === category));
}));
document.getElementById("refresh-menu").addEventListener("click", loadMenu);

document.getElementById("global-search").addEventListener("input", event => {
  const query = event.target.value.toLowerCase();
  renderFoods(foods.filter(food => food.name.toLowerCase().includes(query) || food.category.toLowerCase().includes(query)));
});

function addToCart(id) {
  if (currentUser?.role !== "customer") return toast("Only customers can create a cart.");
  const food = foods.find(item => item.id === id);
  if (!food) return;
  const line = cart.find(item => item.id === id);
  if (line) line.qty += 1; else cart.push({ ...food, qty: 1 });
  renderCart();
  toast(`${food.name} added to your cart`);
}
function changeQty(id, delta) {
  const line = cart.find(item => item.id === id);
  if (!line) return;
  line.qty += delta;
  if (line.qty <= 0) cart = cart.filter(item => item.id !== id);
  renderCart();
}
function subtotal() { return cart.reduce((sum, item) => sum + item.price * item.qty, 0); }
function renderCart() {
  const count = cart.reduce((sum, item) => sum + item.qty, 0);
  document.getElementById("cart-count").textContent = count;
  document.getElementById("fab-count").textContent = count;
  document.getElementById("cart-items").innerHTML = cart.length ? cart.map(item => `
    <div class="cart-line"><div class="food-thumb">${item.emoji}</div><div class="cart-line-info"><b>${escapeHtml(item.name)}</b><small>₹${item.price} each</small></div>
    <div class="qty-controls"><button data-qty="${item.id}" data-delta="-1">−</button><b>${item.qty}</b><button data-qty="${item.id}" data-delta="1">+</button></div></div>`).join("") : '<div class="empty-cart">🛍️<b>Your cart is waiting</b><span>Add something delicious to get started.</span></div>';
  document.querySelectorAll("[data-qty]").forEach(button => button.addEventListener("click", () => changeQty(Number(button.dataset.qty), Number(button.dataset.delta))));
  document.getElementById("cart-discount").textContent = "Calculated securely at checkout";
  document.getElementById("cart-total").textContent = `₹${subtotal()}`;
}

document.getElementById("cart-fab").addEventListener("click", () => document.getElementById("cart-drawer").classList.add("open"));
document.getElementById("close-cart").addEventListener("click", () => document.getElementById("cart-drawer").classList.remove("open"));
document.getElementById("checkout-btn").addEventListener("click", async () => {
  if (!cart.length) return toast("Your cart is empty");
  try {
    const quote = await api("/api/orders/quote", { method: "POST", body: JSON.stringify({ items: cart.map(item => ({ food_id: item.id, quantity: item.qty })) }) });
    document.getElementById("checkout-summary").innerHTML = `<div class="checkout-row"><span>Subtotal</span><b>₹${quote.subtotal.toFixed(2)}</b></div><div class="checkout-row discount"><span>Loyalty savings</span><b>−₹${quote.loyalty_discount.toFixed(2)}</b></div><div class="checkout-row discount"><span>Popular dish savings</span><b>−₹${quote.bestseller_discount.toFixed(2)}</b></div><div class="checkout-row discount"><span>Repeat purchase savings</span><b>−₹${quote.repeat_purchase_discount.toFixed(2)}</b></div><div class="checkout-row checkout-total"><span>Final payable</span><b>₹${quote.total.toFixed(2)}</b></div>`;
    document.getElementById("checkout-modal").classList.add("open");
  } catch (error) { toast(error.message); }
});
document.querySelectorAll("[data-close-modal]").forEach(button => button.addEventListener("click", () => document.getElementById("checkout-modal").classList.remove("open")));
document.getElementById("place-order").addEventListener("click", async () => {
  const button = document.getElementById("place-order"); button.disabled = true;
  try {
    const method = document.querySelector('input[name="payment"]:checked').value;
    const result = await api("/api/orders", { method: "POST", body: JSON.stringify({ items: cart.map(item => ({ food_id: item.id, quantity: item.qty })), payment_method: method, table_code: new URLSearchParams(location.search).get("table") || null }) });
    if (method !== "counter") {
      const payment = await api(`/api/payments/razorpay/create/${result.id}`, { method: "POST" });
      if (!window.Razorpay) throw new Error("Razorpay checkout script did not load. Check your internet connection.");
      const checkout = new Razorpay({ key: payment.key_id, amount: payment.amount, currency: payment.currency, name: "Smart Canteen", description: `Order ${result.token}`, order_id: payment.razorpay_order_id,
        handler: async response => {
          try { await api("/api/payments/razorpay/verify", { method: "POST", body: JSON.stringify({ order_id: result.id, razorpay_order_id: response.razorpay_order_id, razorpay_payment_id: response.razorpay_payment_id, razorpay_signature: response.razorpay_signature }) });
            cart = []; renderCart(); document.getElementById("checkout-modal").classList.remove("open"); document.getElementById("cart-drawer").classList.remove("open"); toast(`Payment successful · ${result.token}`); await loadCustomerOrders();
          } catch (error) { toast(`Payment verification failed: ${error.message}`); }
        }, theme: { color: "#16865b" } });
      checkout.open();
    } else {
      cart = []; renderCart(); document.getElementById("checkout-modal").classList.remove("open"); document.getElementById("cart-drawer").classList.remove("open");
      toast(`Order ${result.token} created · Pay ₹${result.total} at counter`); await loadCustomerOrders();
    }
  } catch (error) { toast(error.message); }
  finally { button.disabled = false; }
});

function renderRecommendations() {
  const element = document.getElementById("recommendations");
  const picks = foods.filter(food => food.is_trending).slice(0, 3);
  element.innerHTML = picks.map(food => `<div class="recommend-card"><div class="recommend-emoji">${food.emoji}</div><div><b>${escapeHtml(food.name)}</b><small>✦ Popular and currently available · ₹${food.price}</small></div></div>`).join("") || '<div class="recommend-card">Recommendations will appear when menu data is available.</div>';
}

async function loadCustomerOrders() {
  if (currentUser?.role !== "customer") return;
  try {
    const orders = await api("/api/orders");
    document.getElementById("customer-orders").innerHTML = orders.length ? orders.map(order => `
      <div class="customer-order-row"><div><b>${escapeHtml(order.token)} · ₹${Number(order.total).toFixed(2)}</b><small>${order.items.map(item => `${escapeHtml(item.name)} × ${item.quantity}`).join(", ")}</small></div>
      <span class="status-badge status-${order.status}">${escapeHtml(order.status)}</span></div>`).join("") : '<div class="panel">No orders yet. Place your first order from the menu.</div>';
  } catch (error) { toast(error.message); }
}

async function updateOrderStatus(orderId, status) {
  try {
    await api(`/api/orders/${orderId}/status`, { method: "PATCH", body: JSON.stringify({ status }) });
    toast(`Order updated to ${status}`);
  } catch (error) { toast(error.message); }
}

async function renderKitchen() {
  if (currentUser?.role !== "chef") return;
  try {
    const orders = await api("/api/orders");
    document.getElementById("chef-pending-count").textContent = orders.filter(o => o.status === "pending").length;
    document.getElementById("chef-preparing-count").textContent = orders.filter(o => o.status === "preparing").length;
    document.getElementById("chef-ready-count").textContent = orders.filter(o => o.status === "ready").length;
    document.getElementById("kitchen-orders").innerHTML = orders.length ? orders.map(order => {
      const next = order.status === "pending" ? "preparing" : "ready";
      const label = order.status === "pending" ? "Start preparing" : "Mark ready";
      return `<article class="kitchen-card"><div class="kitchen-card-top"><span class="eyebrow">${escapeHtml(order.token)}</span><span class="status-badge status-${order.status}">${order.status}</span></div>
      <h3>Order #${order.id}</h3><p>Customer #${order.customer_id} · ₹${order.total}</p><div class="kitchen-items">${order.items.map(item => `${escapeHtml(item.name)} × ${item.quantity}`).join(", ")}</div>
      <div class="kitchen-card-footer"><small>Live order queue</small><button class="small-action" data-kitchen-next="${order.id}" data-status="${next}">${label}</button></div></article>`;
    }).join("") : '<div class="panel">No orders are waiting in the kitchen.</div>';
    document.querySelectorAll("[data-kitchen-next]").forEach(button => button.addEventListener("click", () => updateOrderStatus(Number(button.dataset.kitchenNext), button.dataset.status)));
  } catch (error) { toast(error.message); }
}

async function loadChefProfile() {
  try {
    const chefs = await api("/api/operations/chefs");
    const own = chefs.find(chef => chef.user_id === currentUser.id);
    if (own) {
      chefProfileId = own.id;
      document.getElementById("chef-status").value = own.status;
    }
  } catch (error) { toast(error.message); }
}
document.getElementById("chef-status").addEventListener("change", async event => {
  if (!chefProfileId) return toast("Chef profile was not found.");
  try {
    await api(`/api/operations/chefs/${chefProfileId}/attendance`, { method: "PATCH", body: JSON.stringify({ status: event.target.value }) });
    toast("Your attendance status was updated.");
  } catch (error) { toast(error.message); }
});

async function renderStaff() {
  if (currentUser?.role !== "staff") return;
  try {
    const [orders, stats] = await Promise.all([api("/api/orders"), api("/api/operations/staff-stats")]);
    document.getElementById("staff-ready-count").textContent = stats.ready_for_delivery;
    document.getElementById("staff-delivered-count").textContent = stats.completed_today;
    document.getElementById("delivery-list").innerHTML = orders.length ? orders.map(order => `
      <div class="delivery-row"><div class="delivery-token">${escapeHtml(order.token)}</div><div class="delivery-info"><b>Order #${order.id}</b><small>${order.items.map(item => `${escapeHtml(item.name)} × ${item.quantity}`).join(", ")}</small></div>
      <button class="small-action" data-deliver="${order.id}">Delivered</button></div>`).join("") : '<div class="empty-cart">No ready orders are waiting for delivery.</div>';
    document.querySelectorAll("[data-deliver]").forEach(button => button.addEventListener("click", () => updateOrderStatus(Number(button.dataset.deliver), "completed")));
    document.getElementById("table-map").textContent = "Table occupancy is not configured. Orders placed through a table QR code include the table code.";
  } catch (error) { toast(error.message); }
}

async function loadAdmin() {
  if (currentUser?.role !== "admin") return;
  try {
    const [stats, insights, orders] = await Promise.all([api("/api/operations/analytics"), api("/api/ai/insights"), api("/api/orders")]);
    document.getElementById("kpi-revenue").textContent = "₹" + Math.round(stats.revenue).toLocaleString("en-IN");
    document.getElementById("kpi-orders").textContent = stats.total_orders;
    document.getElementById("kpi-active").textContent = stats.pending + stats.preparing + stats.ready;
    document.getElementById("traffic-label").textContent = insights.traffic_level;
    document.getElementById("admin-orders").innerHTML = orders.slice(0, 5).map(order => `<tr><td>${escapeHtml(order.token)}</td><td>Customer #${order.customer_id}</td><td>₹${order.total}</td><td><span class="status-badge status-${order.status}">${order.status}</span></td></tr>`).join("");
    document.getElementById("ai-insights").innerHTML = insights.recommendations.map((item, index) => `<div class="insight-item"><span>${["↗", "◷", "✦"][index % 3]}</span><p><b>${["Operations note", "Traffic outlook", "AI suggestion"][index % 3]}</b><small>${escapeHtml(item)}</small></p></div>`).join("");
    document.getElementById("kpi-chefs").textContent = (await api("/api/operations/chefs")).filter(x => x.status === "available").length;
    await Promise.all([loadAdminUsers(), loadAdminMenu(), loadAdminInventory()]);
  } catch (error) { toast(`Admin data unavailable: ${error.message}`); }
}

document.getElementById("export-report").addEventListener("click", async () => {
  try {
    const response = await fetch("/api/reports/orders.csv", { headers: { Authorization: `Bearer ${token}` }, credentials: "same-origin" });
    if (!response.ok) throw new Error("Report export failed");
    const blob = await response.blob(); const link = document.createElement("a"); link.href = URL.createObjectURL(blob); link.download = "smart-canteen-orders.csv"; link.click(); URL.revokeObjectURL(link.href);
  } catch (error) { toast(error.message); }
});

async function loadAdminUsers() {
  const box = document.getElementById("admin-users-list"); if (!box) return;
  try { const users = await api("/api/operations/users"); box.innerHTML = users.map(u => `<div class="compact-list-row"><div><b>${escapeHtml(u.name)}</b><small>${escapeHtml(u.email)} · ${u.role} · ${u.is_active ? "Active" : "Inactive"}</small></div>${u.id === currentUser.id ? "<small>YOU</small>" : `<button data-user-toggle="${u.id}" data-active="${!u.is_active}">${u.is_active ? "Deactivate" : "Activate"}</button>`}</div>`).join("") || "No staff accounts yet.";
    box.querySelectorAll("[data-user-toggle]").forEach(btn => btn.addEventListener("click", async () => { try { await api(`/api/operations/users/${btn.dataset.userToggle}/active?active=${btn.dataset.active}`, { method: "PATCH" }); await loadAdminUsers(); toast("Account status updated"); } catch(e) { toast(e.message); } }));
  } catch(e) { box.textContent = e.message; }
}
async function loadAdminMenu() {
  const box = document.getElementById("admin-menu-list"); if (!box) return;
  try { const items = await api("/api/menu/all"); box.innerHTML = items.map(f => `<div class="compact-list-row"><div><b>${escapeHtml(f.name)}</b><small>₹${f.price} · ${escapeHtml(f.category)} · Stock ${f.stock_qty} · ${f.is_active ? "Active" : "Hidden"}</small></div><button data-food-toggle="${f.id}" data-active="${!f.is_active}">${f.is_active ? "Hide" : "Publish"}</button></div>`).join("") || "No menu items yet.";
    box.querySelectorAll("[data-food-toggle]").forEach(btn => btn.addEventListener("click", async () => { try { await api(`/api/menu/${btn.dataset.foodToggle}`, { method: "PATCH", body: JSON.stringify({ is_active: btn.dataset.active === "true" }) }); await loadAdminMenu(); await loadMenu(); } catch(e) { toast(e.message); } }));
  } catch(e) { box.textContent = e.message; }
}
async function loadAdminInventory() {
  const box = document.getElementById("admin-inventory-list"); if (!box) return;
  try { const items = await api("/api/operations/inventory"); box.innerHTML = items.map(x => `<div class="compact-list-row"><div><b>${escapeHtml(x.name)}</b><small>${x.stock_qty} ${escapeHtml(x.unit)} · reorder at ${x.reorder_level} ${escapeHtml(x.unit)}</small></div><span class="status-badge ${x.low_stock ? "status-pending" : "status-ready"}">${x.low_stock ? "Low stock" : "OK"}</span></div>`).join("") || "No ingredients entered yet."; }
  catch(e) { box.textContent = e.message; }
}

document.getElementById("admin-user-form")?.addEventListener("submit", async event => {
  event.preventDefault(); const form=event.currentTarget; const d=Object.fromEntries(new FormData(form));
  try { await api("/api/operations/users", { method:"POST", body:JSON.stringify(d) }); form.reset(); await loadAdminUsers(); toast("Staff account created"); }
  catch(e) { toast(e.message); }
});
document.getElementById("admin-food-form")?.addEventListener("submit", async event => {
  event.preventDefault(); const form=event.currentTarget; const d=Object.fromEntries(new FormData(form)); d.price=Number(d.price); d.stock_qty=Number(d.stock_qty); d.prep_minutes=Number(d.prep_minutes); d.is_trending=form.elements.is_trending.checked;
  try { await api("/api/menu", { method:"POST", body:JSON.stringify(d) }); form.reset(); await Promise.all([loadAdminMenu(),loadMenu()]); toast("Food item added to menu"); }
  catch(e) { toast(e.message); }
});
document.getElementById("admin-ingredient-form")?.addEventListener("submit", async event => {
  event.preventDefault(); const form=event.currentTarget; const d=Object.fromEntries(new FormData(form)); d.stock_qty=Number(d.stock_qty); d.reorder_level=Number(d.reorder_level); d.unit_cost=Number(d.unit_cost);
  try { await api("/api/operations/inventory", { method:"POST", body:JSON.stringify(d) }); form.reset(); await loadAdminInventory(); toast("Ingredient added"); }
  catch(e) { toast(e.message); }
});
document.getElementById("table-qr-form")?.addEventListener("submit", event => {
  event.preventDefault(); const code=event.currentTarget.elements.table_code.value.trim();
  const img=document.createElement("img"); img.src=`/api/qr/table/${encodeURIComponent(code)}`; img.alt=`QR code for table ${code}`; img.style.cssText="width:180px;height:180px;display:block;margin:8px auto";
  const link=document.createElement("a"); link.href=img.src; link.download=`table-${code}-qr.png`; link.textContent="Download QR code"; link.style.cssText="display:block;text-align:center;color:#16865b;font-weight:700";
  const box=document.getElementById("table-qr-result"); box.replaceChildren(img,link);
});
document.getElementById("ai-ask-form")?.addEventListener("submit", async event => {
  event.preventDefault(); const form=event.currentTarget; const answer=document.getElementById("ai-answer"); answer.textContent="Thinking…";
  try { const result=await api("/api/ai/ask", { method:"POST", body:JSON.stringify({ question:form.elements.question.value }) }); answer.textContent=result.answer; }
  catch(e) { answer.textContent=e.message; }
});

async function init() {
  renderCart();
  if (!token) return showAuth();
  try {
    let meResponse = await fetch("/api/auth/me", { headers: { Authorization: `Bearer ${token}` }, credentials: "same-origin" });
    if (meResponse.status === 401) {
      const refreshed = await fetch("/api/auth/refresh", { method: "POST", credentials: "same-origin" });
      if (refreshed.ok) { const session = await refreshed.json(); token=session.access_token; sessionStorage.setItem("sc_token",token); meResponse=await fetch("/api/auth/me",{headers:{Authorization:`Bearer ${token}`},credentials:"same-origin"}); }
    }
    if (!meResponse.ok) throw new Error("Session expired");
    currentUser = await meResponse.json();
    sessionStorage.setItem("sc_user", JSON.stringify(currentUser));
    hideAuth();
    applyRole();
    await loadMenu();
    if (currentUser.role === "customer") await loadCustomerOrders();
    if (currentUser.role === "chef") await loadChefProfile();
    connectRealtime();
  } catch (error) {
    logout("Please sign in to continue.");
  }
}

init();
