const state = {
  token: localStorage.getItem("parkease_token") || "",
  user: null,
};

const els = {
  app: document.getElementById("app"),
  nav: document.getElementById("nav"),
  userChip: document.getElementById("user-chip"),
  userLabel: document.getElementById("user-label"),
  logoutBtn: document.getElementById("logout-btn"),
  toast: document.getElementById("toast"),
};

function toast(message, isError = false) {
  const el = els.toast;
  if (!el) return;
  el.hidden = false;
  el.textContent = message;
  el.classList.toggle("error", isError);
  // Force top-center even if an old cached stylesheet still says bottom-right
  el.style.cssText = [
    "position:fixed",
    "left:50%",
    "top:1rem",
    "right:auto",
    "bottom:auto",
    "transform:translateX(-50%)",
    "z-index:9999",
    "max-width:min(420px,calc(100% - 2rem))",
    "padding:0.9rem 1.15rem",
    "border-radius:14px",
    "background:#182338",
    "border:1px solid rgba(255,255,255,0.12)",
    "box-shadow:0 12px 40px rgba(0,0,0,0.35)",
    "color:#f4f7ff",
    "text-align:center",
    "font:600 0.95rem/1.35 'DM Sans',sans-serif",
    isError ? "border-color:rgba(255,107,122,0.55)" : "",
  ].filter(Boolean).join(";");
  clearTimeout(el._t);
  el._t = setTimeout(() => {
    el.hidden = true;
  }, 2600);
}

function setFormMessage(form, message, type = "error") {
  if (!form) return;
  let box = form.querySelector(".form-error, .form-success");
  if (!box) {
    box = document.createElement("div");
    form.insertBefore(box, form.querySelector("button[type='submit']") || form.firstChild);
  }
  box.className = type === "success" ? "form-success visible" : "form-error visible";
  box.textContent = message;
}

function clearFormMessage(form) {
  form?.querySelectorAll(".form-error, .form-success").forEach((el) => {
    el.classList.remove("visible");
    el.textContent = "";
  });
}

function isAdmin(user = state.user) {
  const role = String(user?.role || "").toLowerCase();
  return role === "admin";
}

async function api(path, options = {}) {
  const headers = { ...(options.headers || {}) };
  if (state.token) headers.Authorization = `Bearer ${state.token}`;

  let body = options.body;
  if (body && !(body instanceof URLSearchParams) && !(body instanceof FormData)) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(body);
  }

  const res = await fetch(path, { ...options, headers, body });
  const type = res.headers.get("content-type") || "";
  let data = null;
  if (type.includes("application/json")) data = await res.json();
  else if (type.includes("image/")) data = await res.blob();
  else if (res.status !== 204) data = await res.text();

  if (!res.ok) {
    const detail = data?.detail;
    const msg = Array.isArray(detail)
      ? detail.map((d) => d.msg || JSON.stringify(d)).join(", ")
      : detail || res.statusText || "Request failed";
    const err = new Error(msg);
    err.status = res.status;
    throw err;
  }
  return data;
}

function setAuth(token, user) {
  state.token = token || "";
  state.user = user || null;
  if (token) localStorage.setItem("parkease_token", token);
  else localStorage.removeItem("parkease_token");

  const loggedIn = Boolean(token && user);
  const admin = loggedIn && isAdmin(user);
  els.nav.hidden = !loggedIn;
  els.userChip.hidden = !loggedIn;

  document.querySelectorAll(".nav-user").forEach((el) => {
    el.hidden = !loggedIn || admin;
  });
  document.querySelectorAll(".nav-admin").forEach((el) => {
    el.hidden = !loggedIn || !admin;
  });

  const brand = document.getElementById("brand-link");
  if (brand) {
    brand.setAttribute("href", !loggedIn ? "#/login" : admin ? "#/admin" : "#/home");
  }

  els.userLabel.textContent = loggedIn
    ? `${user.name} · ${admin ? "Admin" : "User"}`
    : "";
}

async function refreshMe() {
  if (!state.token) {
    setAuth("", null);
    return null;
  }
  try {
    const user = await api("/auth/me");
    setAuth(state.token, user);
    return user;
  } catch (err) {
    // Only clear session on auth failure — network blips must not log people out
    if (err?.status === 401 || err?.status === 403) {
      setAuth("", null);
    }
    return null;
  }
}

/** Match /book but not /bookings; match /admin and /admin/slots. */
function pathMatches(path, base) {
  return path === base || path.startsWith(`${base}/`);
}

function pathMatchesAny(path, bases) {
  return bases.some((base) => pathMatches(path, base));
}

function route() {
  const hash = location.hash || "#/home";
  const [path, query = ""] = hash.replace(/^#/, "").split("?");
  return {
    path: path || "/home",
    params: Object.fromEntries(new URLSearchParams(query)),
  };
}

function setActiveNav(name) {
  document.querySelectorAll("[data-nav]").forEach((a) => {
    a.classList.toggle("active", a.dataset.nav === name);
  });
}

function localDateTimeValue(date = new Date()) {
  const pad = (n) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

function toApiDateTime(value) {
  return value.length === 16 ? `${value}:00` : value;
}

function formatWhen(iso) {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return String(iso).replace("T", " ").slice(0, 16);
  return d.toLocaleString([], {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function badgeClass(status) {
  const s = String(status || "").toLowerCase();
  if (["available", "paid", "checked_in"].includes(s)) return "ok";
  if (["completed", "reserved"].includes(s)) return "warn";
  if (["cancelled", "expired", "maintenance", "occupied", "pending", "unpaid", "held"].includes(s)) {
    return s === "pending" || s === "unpaid" || s === "held" ? "warn" : "danger";
  }
  return "";
}

function statusLabel(status) {
  return String(status || "").replaceAll("_", " ");
}

function money(value) {
  if (value == null || value === "") return "—";
  const n = Number(value);
  if (Number.isNaN(n)) return String(value);
  return n.toFixed(2);
}

function isPaid(paymentStatus) {
  return String(paymentStatus || "").toLowerCase() === "paid";
}

/** Payment badge text — never say "paid" unless actually paid. */
function paymentBadge(reservation) {
  const status = String(reservation.status || "").toLowerCase();
  const payment = String(reservation.payment_status || "").toLowerCase();
  if (payment === "paid") {
    return `<span class="badge ok">paid</span>`;
  }
  if (status === "completed") {
    const amt =
      reservation.total_amount != null ? ` · ₹${money(reservation.total_amount)}` : "";
    return `<span class="badge warn">unpaid${amt}</span>`;
  }
  // Not checked out yet — no payment due
  return `<span class="badge">no bill yet</span>`;
}

function parkingFeeForHours(hours) {
  const h = Number(hours);
  if (!Number.isFinite(h) || h < 0) return 10;
  if (h >= 24) return null;
  if (h < 5) return 10;
  if (h < 10) return 20;
  return 30;
}

function feeTierHint() {
  return "Under 5h ₹10 · 5–10h ₹20 · 10–24h ₹30 · max 23h booking";
}

function holdSecondsLeft(expiresAt) {
  if (!expiresAt) return 0;
  const end = new Date(expiresAt).getTime();
  if (Number.isNaN(end)) return 0;
  return Math.max(0, Math.ceil((end - Date.now()) / 1000));
}

function formatHoldCountdown(totalSeconds) {
  const s = Math.max(0, Number(totalSeconds) || 0);
  const m = Math.floor(s / 60);
  const sec = s % 60;
  return `${String(m).padStart(2, "0")}:${String(sec).padStart(2, "0")}`;
}

function billBreakdownHtml(bill, { showPayActions = false } = {}) {
  if (!bill) return "";
  const paid = isPaid(bill.payment_status);
  const heading = paid ? "Paid" : "Amount due";
  return `
    <div class="callout bill-box ${paid ? "bill-paid" : "bill-due"}" style="margin-top:1rem">
      <strong>${heading}</strong>
      <div class="meta" style="margin-top:0.4rem">${bill.fee_note || feeTierHint()}</div>
      <div class="bill-lines">
        <div class="bill-line total"><span>${paid ? "Total paid" : "Pay now"}</span><span>₹${money(bill.total_amount)}</span></div>
      </div>
      ${showPayActions && !paid ? `<div class="meta">Scan the UPI QR, then wait for gate staff to confirm.</div>` : ""}
    </div>
  `;
}

async function fetchBill(reservationId) {
  return api(`/billing/reservations/${reservationId}`);
}

async function markReservationPaid(reservationId, paymentMethod) {
  return api(`/billing/reservations/${reservationId}/pay`, {
    method: "POST",
    body: { payment_method: paymentMethod },
  });
}

async function markPaidByToken(qrToken, paymentMethod) {
  return api(`/billing/checkout/${encodeURIComponent(qrToken)}/pay`, {
    method: "POST",
    body: { payment_method: paymentMethod },
  });
}

async function fetchCheckout(qrToken) {
  return api(`/billing/checkout/${encodeURIComponent(qrToken)}`);
}

function loadRazorpayScript() {
  return Promise.reject(new Error("Card checkout is disabled"));
}

async function startRazorpayCheckout() {
  throw new Error("Card checkout is disabled");
}

/* ---------------- Views ---------------- */

function maskUpi(vpa) {
  const raw = String(vpa || "");
  const at = raw.indexOf("@");
  if (at <= 0) return "ParkEase UPI";
  const user = raw.slice(0, at);
  const host = raw.slice(at);
  if (user.length <= 2) return `••${host}`;
  return `${user.slice(0, 2)}•••${user.slice(-1)}${host}`;
}

async function viewPay(params) {
  setActiveNav("");
  const token = String(params.token || "").trim();
  els.app.innerHTML = `<div class="panel"><p class="empty">Loading payment…</p></div>`;
  if (!token) {
    els.app.innerHTML = `<div class="panel"><p class="empty">Missing payment token. Check out at the gate first.</p></div>`;
    return;
  }

  let pollTimer = null;
  const stopPoll = () => {
    if (pollTimer) {
      clearInterval(pollTimer);
      pollTimer = null;
    }
  };

  const paint = async () => {
    const checkout = await fetchCheckout(token);
    const paid = isPaid(checkout.payment_status);
    const amount = money(checkout.total_amount);

    if (paid) {
      stopPoll();
      els.app.innerHTML = `
        <div class="pay-shell">
          <div class="panel pay-card pay-success">
            <div class="pay-success-mark" aria-hidden="true">✓</div>
            <p class="pay-kicker">ParkEase</p>
            <h1 class="pay-title">Payment successful</h1>
            <p class="pay-sub">You can leave the parking. Thank you.</p>
            <div class="pay-total-block">
              <span class="pay-total-label">Amount paid</span>
              <span class="pay-total-value">₹${amount}</span>
            </div>
            <dl class="pay-receipt">
              <div><dt>Slot</dt><dd>${checkout.slot_number}</dd></div>
              <div><dt>Floor</dt><dd>${checkout.floor}</dd></div>
              <div><dt>Vehicle</dt><dd>${checkout.vehicle_number}</dd></div>
            </dl>
            <div class="row" style="justify-content:center">
              ${state.token && isAdmin()
                ? `<a class="btn" href="#/gate" data-link>Back to gate</a>`
                : state.token
                  ? `<a class="btn" href="#/reservations" data-link>My bookings</a>`
                  : ""}
            </div>
          </div>
        </div>
      `;
      return;
    }

    const adminUser = Boolean(state.token && isAdmin());
    const upiOn = Boolean(checkout.upi_uri && checkout.upi_vpa);
    const upiQr = upiOn
      ? `/billing/checkout/${encodeURIComponent(token)}/upi-qr?ts=${Date.now()}`
      : "";

    els.app.innerHTML = `
      <div class="pay-shell">
        <div class="panel pay-card">
          <p class="pay-kicker">ParkEase checkout</p>
          <h1 class="pay-title">Scan & pay</h1>
          <p class="pay-sub">${checkout.fee_note || feeTierHint()}</p>

          <div class="pay-total-block">
            <span class="pay-total-label">Amount to pay</span>
            <span class="pay-total-value">₹${amount}</span>
          </div>

          <dl class="pay-receipt">
            <div><dt>Slot</dt><dd>${checkout.slot_number}</dd></div>
            <div><dt>Vehicle</dt><dd>${checkout.vehicle_number}</dd></div>
          </dl>

          ${upiOn ? `
            <div class="pay-qr">
              <img src="${upiQr}" alt="UPI payment QR" />
              <p class="meta">Scan with any UPI app · ${maskUpi(checkout.upi_vpa)}</p>
            </div>
            <div class="callout" style="margin-top:1rem">
              <strong>After you pay</strong>
              <p class="meta" style="margin-top:0.4rem">
                Keep this screen open and show it to gate staff. They will confirm payment.
              </p>
            </div>
          ` : `
            <div class="callout bill-due">
              <strong>UPI QR unavailable</strong>
              <p class="meta" style="margin-top:0.45rem">
                ${adminUser
                  ? "Set UPI_VPA in server .env and restart, or confirm cash below."
                  : "Please pay at the gate counter."}
              </p>
            </div>
          `}

          ${adminUser ? `
            <div class="gate-confirm">
              <p class="meta" style="margin-bottom:0.65rem">Confirm only after ₹${amount} is received.</p>
              <button type="button" class="btn pay-cta" id="confirm-paid">Payment done</button>
            </div>
          ` : `
            <p class="meta" style="text-align:center;margin-top:1rem">Waiting for gate confirmation…</p>
          `}
          <div id="pay-status" class="pay-status"></div>
        </div>
      </div>
    `;

    const confirmBtn = document.getElementById("confirm-paid");
    if (confirmBtn) {
      confirmBtn.onclick = async () => {
        confirmBtn.disabled = true;
        try {
          await markPaidByToken(token, "upi");
          toast(`Payment confirmed · ₹${amount}`);
          await paint();
        } catch (err) {
          confirmBtn.disabled = false;
          toast(err.message, true);
        }
      };
    }
  };

  try {
    await paint();
    pollTimer = setInterval(async () => {
      const path = (location.hash || "").split("?")[0];
      if (path !== "#/pay") {
        stopPoll();
        return;
      }
      try {
        const checkout = await fetchCheckout(token);
        if (isPaid(checkout.payment_status)) {
          await paint();
        }
      } catch (_) { /* keep waiting */ }
    }, 3000);
  } catch (err) {
    stopPoll();
    els.app.innerHTML = `<div class="panel"><p class="empty">${err.message}</p></div>`;
  }
}

function viewAuth(mode = "login") {
  // Auth screen never shows nav / logout chip
  els.nav.hidden = true;
  els.userChip.hidden = true;
  els.userLabel.textContent = "";
  setActiveNav("");
  const isLogin = mode !== "register";
  els.app.innerHTML = `
    <section class="hero" style="text-align:center">
      <h1 style="max-width:none;margin-left:auto;margin-right:auto">ParkEase</h1>
      <p style="margin-left:auto;margin-right:auto">Book parking, get a QR, check in at the gate.</p>
    </section>
    <div class="auth-wrap">
      <div class="panel">
        <div class="tabs" role="tablist">
          <button type="button" class="tab ${isLogin ? "active" : ""}" id="tab-login">Log in</button>
          <button type="button" class="tab ${!isLogin ? "active" : ""}" id="tab-register">Create account</button>
        </div>
        ${isLogin ? `
          <form id="login-form">
            <div class="form-error" id="auth-message" aria-live="polite"></div>
            <label>Email<input name="email" type="email" required autocomplete="username" placeholder="you@email.com" /></label>
            <label>Password<input name="password" type="password" required autocomplete="current-password" placeholder="Enter your password" /></label>
            <button class="btn" type="submit" style="width:100%">Log in</button>
          </form>
        ` : `
          <form id="register-form">
            <div class="form-error" id="auth-message" aria-live="polite"></div>
            <label>Name<input name="name" required placeholder="Your name" autocomplete="name" /></label>
            <label>Email<input name="email" type="email" required placeholder="you@email.com" autocomplete="email" /></label>
            <label>Password<input name="password" type="password" minlength="6" required placeholder="At least 6 characters" autocomplete="new-password" /></label>
            <button class="btn" type="submit" style="width:100%">Create account</button>
          </form>
        `}
      </div>
    </div>
  `;

  document.getElementById("tab-login").onclick = () => viewAuth("login");
  document.getElementById("tab-register").onclick = () => viewAuth("register");

  const loginForm = document.getElementById("login-form");
  if (loginForm) {
    loginForm.onsubmit = async (e) => {
      e.preventDefault();
      clearFormMessage(loginForm);
      const fd = new FormData(e.target);
      try {
        const body = new URLSearchParams();
        body.set("username", fd.get("email"));
        body.set("password", fd.get("password"));
        const tokenRes = await api("/auth/login", { method: "POST", body });
        state.token = tokenRes.access_token;
        localStorage.setItem("parkease_token", state.token);
        await refreshMe();
        location.hash = isAdmin() ? "#/gate" : "#/home";
      } catch (err) {
        setFormMessage(loginForm, err.message, "error");
      }
    };
  }

  const registerForm = document.getElementById("register-form");
  if (registerForm) {
    registerForm.onsubmit = async (e) => {
      e.preventDefault();
      clearFormMessage(registerForm);
      const fd = new FormData(e.target);
      try {
        await api("/auth/register", {
          method: "POST",
          body: {
            name: fd.get("name"),
            email: fd.get("email"),
            password: fd.get("password"),
          },
        });
        viewAuth("login");
        const nextLogin = document.getElementById("login-form");
        if (nextLogin) {
          setFormMessage(nextLogin, "Account created. Please log in.", "success");
        }
      } catch (err) {
        setFormMessage(registerForm, err.message, "error");
      }
    };
  }
}

async function viewHome() {
  setActiveNav("home");
  els.app.innerHTML = `<div class="panel"><p class="empty">Loading…</p></div>`;
  try {
    const [vehicles, slots, reservations] = await Promise.all([
      api("/vehicles/"),
      api("/parking-slots/"),
      api("/reservations/"),
    ]);
    const available = slots.filter((s) => String(s.status).toLowerCase() === "available");
    const active = reservations.filter((r) =>
      ["reserved", "checked_in"].includes(String(r.status).toLowerCase())
    );

    const step3Title = active.length
      ? "Show QR at the gate"
      : "Wait for your booking";
    const step3Meta = active.length
      ? `${active.length} ready — open My bookings for the QR`
      : "No booking yet — book a slot first";

    els.app.innerHTML = `
      <section class="hero">
        <h1>Hello, ${state.user.name.split(" ")[0]}</h1>
        <p>Add a vehicle, book a slot, then show your QR to gate staff when you arrive.</p>
      </section>
      <div class="steps">
        <div class="step">
          <div class="num">Step 1</div>
          <strong>Add a vehicle</strong>
          <span>${vehicles.length ? `${vehicles.length} saved` : "Required before booking"}</span>
        </div>
        <div class="step">
          <div class="num">Step 2</div>
          <strong>Book a slot</strong>
          <span>${available.length} bays open</span>
        </div>
        <div class="step">
          <div class="num">Step 3</div>
          <strong>${step3Title}</strong>
          <span>${step3Meta}</span>
        </div>
      </div>
      <div class="grid-2">
        <div class="panel">
          <h2>Quick actions</h2>
          <div class="row">
            <a class="btn" href="#/vehicles" data-link>Manage vehicles</a>
            <a class="btn ghost" href="#/book" data-link>Book a slot</a>
            <a class="btn ghost" href="#/reservations" data-link>My bookings</a>
          </div>
          ${!vehicles.length ? `<div class="callout" style="margin-top:1rem">You need a vehicle before you can reserve. <a href="#/vehicles" data-link>Add one now</a>.</div>` : ""}
        </div>
        <div class="panel">
          <h2>Active bookings</h2>
          <div class="list">
            ${active.length ? active.map((r) => `
              <a class="item item-link" href="#/reservations?id=${r.id}" data-link>
                <strong>${r.slot_number}</strong>
                <div class="meta">${formatWhen(r.reservation_start)} → ${formatWhen(r.reservation_end)}</div>
                <span class="badge ${badgeClass(r.status)}">${statusLabel(r.status)}</span>
              </a>
            `).join("") : `<p class="empty">No active bookings yet.</p>`}
          </div>
        </div>
      </div>
    `;
  } catch (err) {
    els.app.innerHTML = `<div class="panel"><p class="empty">${err.message}</p></div>`;
  }
}

async function viewVehicles() {
  setActiveNav("vehicles");
  els.app.innerHTML = `<div class="panel"><p class="empty">Loading…</p></div>`;
  try {
    const vehicles = await api("/vehicles/");
    els.app.innerHTML = `
      <section class="hero">
        <h1>Vehicles</h1>
        <p>Save the cars or bikes you will park with.</p>
      </section>
      <div class="grid-2">
        <div class="panel">
          <h2>Your vehicles</h2>
          <div class="form-error" id="vehicle-list-error" aria-live="polite"></div>
          <div class="list">
            ${vehicles.length ? vehicles.map((v) => `
              <div class="item">
                <strong>${v.vehicle_number}</strong>
                <div class="meta">${statusLabel(v.vehicle_type)}${v.vehicle_model ? ` · ${v.vehicle_model}` : ""}</div>
                <button class="btn danger small" data-del="${v.id}" style="margin-top:0.6rem">Delete</button>
              </div>
            `).join("") : `<p class="empty">No vehicles yet. Add one on the right.</p>`}
          </div>
        </div>
        <form class="panel" id="vehicle-form">
          <h2>Add vehicle</h2>
          <div class="form-error" aria-live="polite"></div>
          <label>Plate number<input name="vehicle_number" required placeholder="MH12AB1234" /></label>
          <label>Type
            <select name="vehicle_type">
              <option value="car">Car</option>
              <option value="bike">Bike</option>
              <option value="suv">SUV</option>
              <option value="ev">EV</option>
            </select>
          </label>
          <label>Model (optional)<input name="vehicle_model" placeholder="Honda City" /></label>
          <button class="btn" type="submit">Save vehicle</button>
        </form>
      </div>
    `;

    document.getElementById("vehicle-form").onsubmit = async (e) => {
      e.preventDefault();
      const form = e.target;
      clearFormMessage(form);
      const fd = new FormData(form);
      try {
        await api("/vehicles/", {
          method: "POST",
          body: {
            vehicle_number: fd.get("vehicle_number"),
            vehicle_type: fd.get("vehicle_type"),
            vehicle_model: fd.get("vehicle_model") || null,
          },
        });
        toast("Vehicle saved");
        viewVehicles();
      } catch (err) {
        setFormMessage(form, err.message, "error");
      }
    };

    els.app.querySelectorAll("[data-del]").forEach((btn) => {
      btn.onclick = async () => {
        const errorBox = document.getElementById("vehicle-list-error");
        if (errorBox) {
          errorBox.classList.remove("visible");
          errorBox.textContent = "";
        }
        try {
          await api(`/vehicles/${btn.dataset.del}`, { method: "DELETE" });
          toast("Vehicle deleted");
          viewVehicles();
        } catch (err) {
          if (errorBox) {
            errorBox.className = "form-error visible";
            errorBox.textContent = err.message;
          } else {
            toast(err.message, true);
          }
        }
      };
    });
  } catch (err) {
    els.app.innerHTML = `<div class="panel"><p class="empty">${err.message}</p></div>`;
  }
}

function baySeatClass(status) {
  const s = String(status || "").toLowerCase();
  if (s === "available") return "bay available";
  if (s === "occupied" || s === "held") return "bay occupied";
  if (s === "maintenance") return "bay maintenance";
  return "bay occupied";
}

function bayDisplayStatus(slot) {
  return String(slot.display_status || slot.status || "").toLowerCase();
}

function vehiclesForFloor(vehicles, floor) {
  if (Number(floor) === 1) {
    return vehicles.filter((v) => v.vehicle_type === "bike");
  }
  return vehicles.filter((v) => ["car", "suv", "ev"].includes(v.vehicle_type));
}

function shortBayLabel(slotNumber) {
  const m = String(slotNumber).match(/(\d+)$/);
  return m ? m[1] : slotNumber;
}

/** Cinema-style dense grid: 10 seats per row. */
function renderFloorMap(slots, floor, { selectable = true, selectedId = null } = {}) {
  const floorSlots = slots
    .filter((s) => Number(s.floor) === floor)
    .sort((a, b) => String(a.slot_number).localeCompare(String(b.slot_number), undefined, { numeric: true }));

  if (!floorSlots.length) {
    return `<p class="empty">No spots on this floor.</p>`;
  }

  const perRow = 10;
  const rows = [];
  for (let i = 0; i < floorSlots.length; i += perRow) {
    rows.push(floorSlots.slice(i, i + perRow));
  }

  const seat = (s) => {
    const st = bayDisplayStatus(s);
    const canPick = selectable && (st === "available" || s.held_by_me);
    const selected = selectedId != null && Number(selectedId) === Number(s.id);
    const label = s.held_by_me && !selected
      ? "Held by you"
      : st === "occupied"
        ? "Occupied / held"
        : statusLabel(st);
    return `
      <button
        type="button"
        class="${baySeatClass(st)}${selected ? " selected" : ""}"
        data-slot-id="${s.id}"
        data-slot-number="${s.slot_number}"
        data-type="${s.vehicle_type}"
        data-price="${s.price_per_hour}"
        data-floor="${s.floor}"
        ${canPick ? "" : "disabled"}
        title="${s.slot_number} · ${label}"
      >
        <span class="bay-num">${shortBayLabel(s.slot_number)}</span>
      </button>
    `;
  };

  return `
    <div class="lot-stage">
      <div class="lot-screen">↓ ENTRANCE</div>
      <div class="lot-grid">
        ${rows.map((row, idx) => `
          <div class="lot-row">
            <span class="lot-row-label">${idx + 1}</span>
            <div class="lot-row-seats">${row.map(seat).join("")}</div>
            <span class="lot-row-label">${idx + 1}</span>
          </div>
        `).join("")}
      </div>
    </div>
  `;
}

function lotLegendHtml(openCount) {
  return `
    <div class="lot-legend">
      <span><i class="lg available"></i> Available</span>
      <span><i class="lg occupied"></i> Occupied</span>
      <span><i class="lg maintenance"></i> Maintenance</span>
      <span><i class="lg selected"></i> Selected</span>
      ${openCount != null ? `<span class="meta">${openCount} open</span>` : ""}
    </div>
  `;
}

async function viewBook() {
  setActiveNav("book");
  els.app.innerHTML = `<div class="panel"><p class="empty">Loading parking map…</p></div>`;
  try {
    const vehicles = await api("/vehicles/");
    let slots = [];
    let selectedFloor = 1;
    let selectedSlot = null;
    let startValue = localDateTimeValue();
    let durationHours = 1;
    let mapBusy = false;
    let pollTimer = null;
    let shellReady = false;
    let holdTickTimer = null;

    const stopHoldTicker = () => {
      if (holdTickTimer) {
        clearInterval(holdTickTimer);
        holdTickTimer = null;
      }
    };

    const paintHoldTimer = () => {
      const timerEl = document.getElementById("hold-timer");
      if (!timerEl || !selectedSlot?.hold_expires_at) return 0;
      const left = holdSecondsLeft(selectedSlot.hold_expires_at);
      timerEl.textContent = formatHoldCountdown(left);
      timerEl.classList.toggle("urgent", left > 0 && left <= 10);
      timerEl.classList.toggle("expired", left <= 0);
      return left;
    };

    const startHoldTicker = () => {
      stopHoldTicker();
      if (!selectedSlot?.hold_expires_at) return;
      paintHoldTimer();
      holdTickTimer = setInterval(async () => {
        const path = location.hash.split("?")[0];
        if (path !== "#/book" && !path.startsWith("#/slots")) {
          stopHoldTicker();
          return;
        }
        const left = paintHoldTimer();
        if (left <= 0) {
          stopHoldTicker();
          selectedSlot = null;
          toast("Hold expired — pick the bay again");
          try {
            await refreshSlots({ keepSelection: false });
            syncMap();
          } catch (_) {
            updateSelectedPanel();
          }
        }
      }, 250);
    };

    const slotsQuery = () => {
      const q = new URLSearchParams({
        start: toApiDateTime(startValue),
        duration_hours: String(durationHours),
      });
      return `/parking-slots/?${q}`;
    };

    const refreshSlots = async ({ keepSelection = true } = {}) => {
      slots = await api(slotsQuery());
      if (keepSelection && selectedSlot) {
        const live = slots.find((s) => Number(s.id) === Number(selectedSlot.id));
        if (!live || (bayDisplayStatus(live) !== "available" && !live.held_by_me)) {
          selectedSlot = null;
        } else {
          selectedSlot = {
            id: live.id,
            slot_number: live.slot_number,
            vehicle_type: live.vehicle_type,
            price_per_hour: live.price_per_hour,
            floor: live.floor,
            hold_expires_at: live.hold_expires_at,
          };
        }
      }
    };

    const updateSelectedPanel = () => {
      const slotIdInput = document.getElementById("slot-id");
      const selectedEl = document.getElementById("lot-selected");
      const vehicleSelect = document.getElementById("vehicle-select");
      const bookBtn = document.getElementById("book-btn");
      if (!selectedEl || !vehicleSelect || !bookBtn) return;

      if (slotIdInput) slotIdInput.value = selectedSlot?.id || "";

      if (selectedSlot) {
        const fee = parkingFeeForHours(durationHours);
        const left = holdSecondsLeft(selectedSlot.hold_expires_at);
        const holdBlock = selectedSlot.hold_expires_at
          ? `<div class="hold-timer-wrap">
               <span class="meta">Bay held — confirm before timer ends</span>
               <span id="hold-timer" class="hold-timer ${left <= 10 ? "urgent" : ""}" aria-live="polite">${formatHoldCountdown(left)}</span>
             </div>`
          : "";
        selectedEl.innerHTML = `
          <strong>${selectedSlot.slot_number}</strong>
          <span class="meta">Floor ${selectedSlot.floor} · Est. ₹${fee} for ${durationHours}h</span>
          ${holdBlock}
        `;
        startHoldTicker();
      } else {
        stopHoldTicker();
        selectedEl.innerHTML = `<span class="meta">Tap a green bay on the map to select it.</span>`;
      }

      const prevVehicle = vehicleSelect.value;
      const matches = selectedSlot
        ? vehiclesForFloor(vehicles, selectedSlot.floor)
        : [];
      vehicleSelect.innerHTML = matches.length
        ? matches.map((v) => `<option value="${v.id}">${v.vehicle_number} · ${statusLabel(v.vehicle_type)}</option>`).join("")
        : `<option value="">${selectedSlot ? "No matching vehicle saved" : "Select a bay first"}</option>`;
      if (prevVehicle && [...vehicleSelect.options].some((o) => o.value === prevVehicle)) {
        vehicleSelect.value = prevVehicle;
      }
      bookBtn.disabled = !selectedSlot || !matches.length;
    };

    const bindBayClicks = () => {
      const mapEl = document.getElementById("lot-map");
      if (!mapEl || mapEl.dataset.bound === "1") return;
      mapEl.dataset.bound = "1";
      mapEl.addEventListener("click", async (e) => {
        const btn = e.target.closest(".bay.available:not(:disabled)");
        if (!btn || mapBusy) return;
        mapBusy = true;
        const form = document.getElementById("reserve-form");
        try {
          const held = await api(`/parking-slots/${btn.dataset.slotId}/hold`, { method: "POST" });
          selectedSlot = {
            id: held.id,
            slot_number: held.slot_number,
            vehicle_type: held.vehicle_type,
            price_per_hour: held.price_per_hour,
            floor: held.floor,
            hold_expires_at: held.hold_expires_at,
          };
          await refreshSlots();
          syncMap();
        } catch (err) {
          if (form) setFormMessage(form, err.message, "error");
          await refreshSlots();
          syncMap();
        } finally {
          mapBusy = false;
        }
      });
    };

    const syncMap = ({ rebuild = false } = {}) => {
      const mapEl = document.getElementById("lot-map");
      const legendEl = document.getElementById("lot-legend");
      if (!mapEl || !legendEl) return;

      const openOnFloor = slots.filter(
        (s) => Number(s.floor) === selectedFloor && bayDisplayStatus(s) === "available"
      ).length;
      legendEl.innerHTML = lotLegendHtml(openOnFloor);

      const existing = mapEl.querySelectorAll(".bay[data-slot-id]");
      const floorSlots = slots.filter((s) => Number(s.floor) === selectedFloor);
      const canPatch =
        !rebuild &&
        existing.length === floorSlots.length &&
        [...existing].every((btn) =>
          floorSlots.some((s) => Number(s.id) === Number(btn.dataset.slotId))
        );

      if (canPatch) {
        existing.forEach((btn) => {
          const slot = floorSlots.find((s) => Number(s.id) === Number(btn.dataset.slotId));
          if (!slot) return;
          const st = bayDisplayStatus(slot);
          const selected = selectedSlot != null && Number(selectedSlot.id) === Number(slot.id);
          const canPick = st === "available" || slot.held_by_me;
          btn.className = `${baySeatClass(st)}${selected ? " selected" : ""}`;
          btn.disabled = !canPick;
          btn.title = `${slot.slot_number} · ${
            slot.held_by_me && !selected
              ? "Held by you"
              : st === "occupied"
                ? "Occupied / held"
                : statusLabel(st)
          }`;
        });
      } else {
        mapEl.innerHTML = renderFloorMap(slots, selectedFloor, {
          selectable: true,
          selectedId: selectedSlot?.id,
        });
      }
      bindBayClicks();

      document.querySelectorAll(".lot-tab").forEach((tab) => {
        tab.classList.toggle("active", Number(tab.dataset.floor) === selectedFloor);
      });
      updateSelectedPanel();
    };

    const ensureShell = () => {
      if (shellReady && document.getElementById("book-shell")) return;

      els.app.innerHTML = `
        <div id="book-shell">
          <section class="hero">
            <h1>Pick a bay</h1>
            <p>Tap a green bay to hold it — a countdown starts while you confirm. Red means reserved, occupied, or held by someone else.</p>
          </section>
          ${!vehicles.length ? `<div class="callout">Add a vehicle first. <a href="#/vehicles" data-link>Go to Vehicles</a></div>` : ""}

          <div class="panel lot-panel">
            <div class="lot-tabs" role="tablist">
              <button type="button" class="lot-tab active" data-floor="1">
                Floor 1 · Two-wheelers (50)
              </button>
              <button type="button" class="lot-tab" data-floor="2">
                Floor 2 · Four-wheelers (50)
              </button>
            </div>
            <div id="lot-legend"></div>
            <div id="lot-map"></div>
          </div>

          <form class="panel" id="reserve-form" style="margin-top:1rem">
            <h2>Confirm booking</h2>
            <div class="form-error" aria-live="polite"></div>
            <input type="hidden" name="slot_id" id="slot-id" value="" required />
            <div class="lot-selected" id="lot-selected">
              <span class="meta">Tap a green bay on the map to select it.</span>
            </div>
            <label>Vehicle
              <select name="vehicle_id" id="vehicle-select" required></select>
            </label>
            <label>Start time
              <input name="start" type="datetime-local" required value="${startValue}" />
            </label>
            <label>Duration
              <select name="duration_hours" id="duration-hours">
                ${[1, 2, 3, 4, 5, 6, 8, 10, 12, 18, 23].map((h) => {
                  const fee = parkingFeeForHours(h);
                  return `<option value="${h}" ${Number(durationHours) === h ? "selected" : ""}>${h} hour${h > 1 ? "s" : ""} · ₹${fee}</option>`;
                }).join("")}
              </select>
            </label>
            <button class="btn" type="submit" id="book-btn" disabled>
              Confirm booking
            </button>
          </form>
        </div>
      `;

      document.querySelectorAll(".lot-tab").forEach((tab) => {
        tab.onclick = async () => {
          const next = Number(tab.dataset.floor);
          if (next === selectedFloor) return;
          if (selectedSlot && Number(selectedSlot.floor) !== next) {
            try {
              await api(`/parking-slots/${selectedSlot.id}/release-hold`, { method: "POST" });
            } catch (_) { /* ignore */ }
            selectedSlot = null;
          }
          selectedFloor = next;
          syncMap({ rebuild: true });
        };
      });

      const startInput = document.querySelector('#reserve-form [name="start"]');
      const durationSelect = document.querySelector('#reserve-form [name="duration_hours"]');
      const onWindowChange = async () => {
        startValue = startInput.value;
        durationHours = Number(durationSelect.value) || 1;
        updateSelectedPanel();
        await refreshSlots();
        syncMap({ rebuild: true });
      };
      startInput.onchange = onWindowChange;
      durationSelect.onchange = onWindowChange;

      document.getElementById("reserve-form").onsubmit = async (e) => {
        e.preventDefault();
        const form = e.target;
        clearFormMessage(form);
        if (!selectedSlot) {
          setFormMessage(form, "Select a bay on the map first", "error");
          return;
        }
        const fd = new FormData(form);
        if (!fd.get("vehicle_id")) {
          setFormMessage(form, "Add a matching vehicle first", "error");
          return;
        }
        try {
          const res = await api("/reservations/", {
            method: "POST",
            body: {
              slot_id: selectedSlot.id,
              vehicle_id: Number(fd.get("vehicle_id")),
              reservation_start: toApiDateTime(fd.get("start")),
              duration_hours: Number(fd.get("duration_hours")),
            },
          });
          toast(`Booked ${res.slot_number}`);
          stopHoldTicker();
          if (pollTimer) clearInterval(pollTimer);
          location.hash = `#/reservations?id=${res.id}`;
        } catch (err) {
          setFormMessage(form, err.message, "error");
          await refreshSlots();
          syncMap();
        }
      };

      shellReady = true;
    };

    await refreshSlots({ keepSelection: false });
    ensureShell();
    syncMap({ rebuild: true });

    if (pollTimer) clearInterval(pollTimer);
    pollTimer = setInterval(async () => {
      const path = location.hash.split("?")[0];
      if (path !== "#/book" && !path.startsWith("#/slots")) {
        clearInterval(pollTimer);
        stopHoldTicker();
        return;
      }
      try {
        await refreshSlots();
        // Patch bay colors only — no full page rebuild (avoids flash)
        syncMap();
      } catch (_) { /* keep current map */ }
    }, 10000);
  } catch (err) {
    els.app.innerHTML = `<div class="panel"><p class="empty">${err.message}</p></div>`;
  }
}

async function viewReservations(params) {
  setActiveNav("reservations");
  els.app.innerHTML = `<div class="panel"><p class="empty">Loading bookings…</p></div>`;
  try {
    const list = await api("/reservations/");
    const focusId = params.id ? Number(params.id) : null;
    const focus = focusId ? list.find((r) => r.id === focusId) : null;

    // Detail page (one booking) — not side-by-side with the list
    if (focus) {
      const status = String(focus.status).toLowerCase();
      const payment = String(focus.payment_status).toLowerCase();

      // Smooth payment: unpaid after check-out always opens checkout page
      if (status === "completed" && !isPaid(payment)) {
        location.hash = `#/pay?token=${encodeURIComponent(focus.qr_token)}`;
        return;
      }

      let qrBlock = "";
      if (!["cancelled", "expired", "completed"].includes(status)) {
        const blob = await api(`/reservations/${focus.id}/qr`);
        const url = URL.createObjectURL(blob);
        qrBlock = `
          <div class="qr-wrap" style="margin-top:1rem"><img src="${url}" alt="QR code" /></div>
          <p class="meta">Show this QR at the gate</p>
        `;
      }

      let billHtml = "";
      if (status === "completed" && isPaid(payment)) {
        billHtml = `
          <div class="pay-total-block" style="margin-top:1rem">
            <span class="pay-total-label">Amount paid</span>
            <span class="pay-total-value">₹${money(focus.total_amount)}</span>
          </div>
          <dl class="pay-receipt">
            <div><dt>Payment method</dt><dd>${statusLabel(focus.payment_method).toUpperCase()}</dd></div>
            <div><dt>Status</dt><dd>Paid</dd></div>
          </dl>
        `;
      } else if (status !== "cancelled" && status !== "expired") {
        try {
          const bill = await fetchBill(focus.id);
          billHtml = `<div class="meta" style="margin-top:0.5rem">${bill.fee_note || feeTierHint()} · Est. ₹${money(bill.total_amount || bill.base_amount)}. Pay after check-out via UPI QR.</div>`;
        } catch {
          billHtml = "";
        }
      }

      els.app.innerHTML = `
        <section class="hero">
          <h1>${focus.slot_number}</h1>
          <p>Booking details.</p>
        </section>
        <div class="single">
          <div class="panel">
            <button type="button" class="btn ghost small" id="back-history">← Back to history</button>
            <div class="meta" style="margin-top:1rem">Floor ${focus.floor} · ${focus.vehicle_number}</div>
            <div class="meta">${formatWhen(focus.reservation_start)} → ${formatWhen(focus.reservation_end)}</div>
            <div class="meta">${focus.estimated_fee != null ? `Booked fee tier ₹${money(focus.estimated_fee)}` : feeTierHint()}</div>
            <div style="margin-top:0.5rem">
              <span class="badge ${badgeClass(focus.status)}">${statusLabel(focus.status)}</span>
              ${paymentBadge(focus)}
            </div>
            ${billHtml}
            ${qrBlock}
            ${status === "reserved" || status === "checked_in" ? `
              <div class="callout" style="margin-top:1rem">
              Show this QR to gate staff for check-in / check-out.
              <div class="meta" style="margin-top:0.5rem">QR token: <code id="qr-token-text">${focus.qr_token}</code></div>
              <button type="button" class="btn small ghost" id="copy-token" style="margin-top:0.5rem">Copy QR token</button>
            </div>
            ` : ""}
            <div class="row" style="margin-top:1rem">
              ${status === "reserved" ? `<button class="btn danger" id="cancel-btn">Cancel</button>` : ""}
            </div>
          </div>
        </div>
      `;

      document.getElementById("back-history").onclick = () => {
        location.hash = "#/reservations";
      };

      const copyBtn = document.getElementById("copy-token");
      if (copyBtn) {
        copyBtn.onclick = async () => {
          try {
            await navigator.clipboard.writeText(focus.qr_token);
            toast("QR token copied");
          } catch {
            toast("Could not copy — select the token manually", true);
          }
        };
      }

      const cancelBtn = document.getElementById("cancel-btn");
      if (cancelBtn) {
        cancelBtn.onclick = async () => {
          try {
            await api(`/reservations/${focus.id}/cancel`, { method: "POST" });
            location.hash = "#/reservations";
          } catch (err) {
            toast(err.message, true);
          }
        };
      }
      return;
    }

    // History list only (full width — no duplicate detail panel)
    els.app.innerHTML = `
      <section class="hero">
        <h1>My bookings</h1>
        <p>Tap a booking to open QR and check-in / check-out.</p>
      </section>
      <div class="single">
        <div class="panel">
          <div class="list">
            ${list.length ? list.map((r) => {
              const unpaid = String(r.status).toLowerCase() === "completed" && !isPaid(r.payment_status);
              const href = unpaid
                ? `#/pay?token=${encodeURIComponent(r.qr_token)}`
                : `#/reservations?id=${r.id}`;
              return `
              <a class="item item-link" href="${href}" data-link>
                <strong>${r.slot_number}</strong>
                <div class="meta">${formatWhen(r.reservation_start)} · ${r.vehicle_number}</div>
                <span class="badge ${badgeClass(r.status)}">${statusLabel(r.status)}</span>
                ${paymentBadge(r)}
                ${unpaid ? `<div class="meta">Tap to pay ₹${money(r.total_amount)}</div>` : ""}
              </a>`;
            }).join("") : `<p class="empty">No bookings yet. <a href="#/book" data-link>Book a slot</a>.</p>`}
          </div>
        </div>
      </div>
    `;
  } catch (err) {
    els.app.innerHTML = `<div class="panel"><p class="empty">${err.message}</p></div>`;
  }
}

async function viewGate() {
  if (!isAdmin()) {
    location.hash = "#/home";
    return;
  }
  setActiveNav("gate");

  let scanner = null;
  let lastToken = "";
  /** @type {Map<string, object>} */
  const sessionLog = new Map();

  els.app.innerHTML = `
    <section class="hero gate-hero">
      <h1>Gate scan</h1>
      <p>Scan QR or paste token → check in / out</p>
    </section>

    <div class="gate-layout">
      <div class="panel gate-panel">
        <div class="gate-col-title"><h2>Scan</h2></div>
        <div class="gate-tools">
          <div class="row">
            <button type="button" class="btn" id="start-scan">Start camera</button>
            <button type="button" class="btn ghost" id="stop-scan">Stop</button>
          </div>
          <div id="qr-reader" class="gate-camera"></div>
          <div class="token-row">
            <input id="manual-token" placeholder="Paste QR token" />
            <button type="button" class="btn" id="lookup-btn">Find</button>
          </div>
        </div>
        <div id="gate-result" class="gate-current"></div>
      </div>

      <div class="panel gate-panel">
        <div class="gate-col-title">
          <h2>At gate</h2>
          <a class="meta" href="#/bookings" data-link>All bookings</a>
        </div>
        <div class="gate-list" id="session-list">
          <p class="empty">No vehicles yet</p>
        </div>
      </div>
    </div>
  `;

  const resultEl = document.getElementById("gate-result");
  const sessionList = document.getElementById("session-list");

  function renderSessionList() {
    const rows = [...sessionLog.values()]
      .filter((b) => {
        const s = String(b.status).toLowerCase();
        const p = String(b.payment_status || "").toLowerCase();
        if (s === "reserved" || s === "checked_in") return true;
        // Stay visible until payment is collected
        if (s === "completed" && p !== "paid") return true;
        return false;
      })
      .reverse();

    if (!rows.length) {
      sessionList.innerHTML = `<p class="empty">No vehicles yet</p>`;
      return;
    }
    sessionList.innerHTML = rows.map((b) => `
      <button type="button" class="gate-row" data-reopen="${b.qr_token}">
        <span class="gate-row-main">
          <strong>${b.slot_number}</strong>
          <span class="meta">${b.vehicle_number}</span>
        </span>
        <span class="gate-row-meta">
          <span class="meta">${formatWhen(b.reservation_start)}</span>
          <span class="badge ${badgeClass(b.status)}">${statusLabel(b.status)}</span>
          ${paymentBadge(b)}
        </span>
      </button>
    `).join("");

    sessionList.querySelectorAll("[data-reopen]").forEach((btn) => {
      btn.onclick = () => {
        document.getElementById("manual-token").value = btn.dataset.reopen;
        lastToken = "";
        showBooking(btn.dataset.reopen);
      };
    });
  }

  function remember(booking) {
    sessionLog.set(booking.qr_token, { ...booking });
    renderSessionList();
  }

  async function stopScanner() {
    if (scanner) {
      try {
        await scanner.stop();
        await scanner.clear();
      } catch {
        /* ignore */
      }
      scanner = null;
    }
  }

  async function showBooking(token) {
    const clean = String(token || "").trim();
    if (!clean) {
      resultEl.innerHTML = `<div class="form-error visible">Paste a token first</div>`;
      return;
    }
    if (clean === lastToken && resultEl.dataset.token === clean) return;
    lastToken = clean;

    resultEl.innerHTML = `<p class="empty">Loading…</p>`;
    try {
      const booking = await api(`/reservations/by-token/${encodeURIComponent(clean)}`);
      const status = String(booking.status).toLowerCase();
      const payment = String(booking.payment_status || "").toLowerCase();
      remember(booking);
      resultEl.dataset.token = clean;

      let bill = null;
      if (status === "completed" || status === "checked_in") {
        try {
          bill = await fetchBill(booking.id);
        } catch {
          bill = null;
        }
      }
      const showPay = status === "completed" && !isPaid(payment);
      if (showPay) {
        // Prefer payment screen; keep a short hand-off here too
        resultEl.innerHTML = `
          <div class="gate-current-card">
            <div class="gate-row-main">
              <strong>${booking.slot_number}</strong>
              <span class="meta">Amount due ₹${money(booking.total_amount)} · unpaid</span>
            </div>
            <div class="row" style="margin-top:0.75rem">
              <a class="btn" href="#/pay?token=${encodeURIComponent(clean)}">Open checkout · ₹${money(booking.total_amount)}</a>
            </div>
          </div>
        `;
        return;
      }

      let billHint = "";
      if (status === "checked_in") {
        try {
          bill = await fetchBill(booking.id);
          billHint = `<div class="meta" style="margin-top:0.65rem">Est. on exit: ₹${money(bill.base_amount)} — checkout opens automatically after check-out.</div>`;
        } catch {
          billHint = "";
        }
      }

      resultEl.innerHTML = `
        <div class="gate-current-card">
          <div class="gate-row-main">
            <strong>${booking.slot_number}</strong>
            <span class="meta">${booking.vehicle_number} · ${formatWhen(booking.reservation_start)} – ${formatWhen(booking.reservation_end)}</span>
          </div>
          <div class="row" style="margin-top:0.65rem">
            <span class="badge ${badgeClass(booking.status)}">${statusLabel(booking.status)}</span>
            ${paymentBadge(booking)}
            ${status === "reserved" ? `<button class="btn small" id="gate-checkin">Check in</button>` : ""}
            ${status === "checked_in" ? `<button class="btn small" id="gate-checkout">Check out & pay</button>` : ""}
          </div>
          ${billHint}
        </div>
      `;

      const checkInBtn = document.getElementById("gate-checkin");
      const checkOutBtn = document.getElementById("gate-checkout");

      if (checkInBtn) {
        checkInBtn.onclick = async () => {
          resultEl.querySelector(".form-error")?.remove();
          try {
            const updated = await api("/reservations/check-in", {
              method: "POST",
              body: { qr_token: clean },
            });
            lastToken = "";
            remember(updated);
            await showBooking(clean);
          } catch (err) {
            resultEl.insertAdjacentHTML(
              "afterbegin",
              `<div class="form-error visible">${err.message}</div>`
            );
          }
        };
      }
      if (checkOutBtn) {
        checkOutBtn.onclick = async () => {
          resultEl.querySelector(".form-error")?.remove();
          try {
            const done = await api("/reservations/check-out", {
              method: "POST",
              body: { qr_token: clean },
            });
            remember(done);
            location.hash = `#/pay?token=${encodeURIComponent(clean)}`;
          } catch (err) {
            resultEl.insertAdjacentHTML(
              "afterbegin",
              `<div class="form-error visible">${err.message}</div>`
            );
          }
        };
      }
    } catch (err) {
      resultEl.innerHTML = `<div class="form-error visible">${err.message}</div>`;
    }
  }

  document.getElementById("lookup-btn").onclick = () => {
    showBooking(document.getElementById("manual-token").value);
  };

  document.getElementById("start-scan").onclick = async () => {
    if (typeof Html5Qrcode === "undefined") {
      resultEl.innerHTML = `<div class="form-error visible">Scanner failed to load</div>`;
      return;
    }
    await stopScanner();
    scanner = new Html5Qrcode("qr-reader");
    try {
      await scanner.start(
        { facingMode: "environment" },
        { fps: 8, qrbox: { width: 200, height: 200 } },
        async (decoded) => {
          document.getElementById("manual-token").value = decoded;
          await showBooking(decoded);
        },
        () => {}
      );
    } catch (err) {
      resultEl.innerHTML = `<div class="form-error visible">${err?.message || "Could not open camera"}</div>`;
      scanner = null;
    }
  };

  document.getElementById("stop-scan").onclick = async () => {
    await stopScanner();
  };

  const onLeave = async () => {
    await stopScanner();
    window.removeEventListener("hashchange", onLeave);
  };
  window.addEventListener("hashchange", onLeave);
}

async function viewAdmin() {
  if (!isAdmin()) {
    location.hash = "#/home";
    return;
  }
  setActiveNav("admin");
  els.app.innerHTML = `<div class="panel"><p class="empty">Loading occupancy…</p></div>`;
  try {
    const [stats, slots, occupancy] = await Promise.all([
      api("/dashboard/stats"),
      api("/parking-slots/"),
      api("/dashboard/occupancy"),
    ]);
    let mapFloor = 1;
    let focusSlotId = null;
    const bySlotId = Object.fromEntries(occupancy.map((o) => [String(o.slot_id), o]));

    const occupancyDetailHtml = (o) => {
      if (!o) {
        return `<p class="empty">Tap a bay on the map, or pick a row below.</p>`;
      }
      if (!o.vehicle_number && !o.held) {
        return `
          <div class="occ-detail">
            <div class="occ-detail-head">
              <strong>${o.slot_number}</strong>
              <span class="badge ${badgeClass(o.display_status)}">${statusLabel(o.display_status)}</span>
            </div>
            <div class="meta">Floor ${o.floor} · ${feeTierHint()}</div>
            <p class="empty" style="margin-top:0.75rem">No active vehicle on this bay.</p>
          </div>
        `;
      }
      return `
        <div class="occ-detail">
          <div class="occ-detail-head">
            <strong>${o.slot_number}</strong>
            <span class="badge ${badgeClass(o.booking_status || o.display_status)}">${statusLabel(o.booking_status || o.display_status)}</span>
            ${o.payment_status ? paymentBadge({ payment_status: o.payment_status }) : ""}
          </div>
          ${o.vehicle_number ? `
            <div class="occ-plate">${o.vehicle_number}</div>
            <div class="meta">${statusLabel(o.vehicle_type)}${o.vehicle_model ? ` · ${o.vehicle_model}` : ""}</div>
            <div class="occ-grid">
              <div><span class="meta">Driver</span><strong>${o.driver_name || "—"}</strong></div>
              <div><span class="meta">Email</span><strong>${o.driver_email || "—"}</strong></div>
              <div><span class="meta">Booked window</span><strong>${formatWhen(o.reservation_start)} → ${formatWhen(o.reservation_end)}</strong></div>
              <div><span class="meta">Check-in</span><strong>${o.check_in_time ? formatWhen(o.check_in_time) : "Not yet"}</strong></div>
              <div><span class="meta">Check-out</span><strong>${o.check_out_time ? formatWhen(o.check_out_time) : "Still parked / not exited"}</strong></div>
              <div><span class="meta">Amount</span><strong>${o.total_amount != null ? `₹${money(o.total_amount)}` : "—"}</strong></div>
            </div>
          ` : ""}
          ${o.held && !o.vehicle_number ? `
            <div class="meta" style="margin-top:0.65rem">Soft-held until ${formatWhen(o.hold_expires_at)}</div>
          ` : ""}
          ${o.held && o.vehicle_number ? `
            <div class="meta" style="margin-top:0.65rem">Also soft-held until ${formatWhen(o.hold_expires_at)}</div>
          ` : ""}
        </div>
      `;
    };

    const liveRows = occupancy.filter(
      (o) => o.vehicle_number || o.held || o.display_status === "occupied" || o.display_status === "reserved"
    );

    const paint = () => {
      const openOnFloor = slots.filter(
        (s) => Number(s.floor) === mapFloor && bayDisplayStatus(s) === "available"
      ).length;
      const focus = focusSlotId != null ? bySlotId[String(focusSlotId)] : null;
      const floorLive = liveRows.filter((o) => Number(o.floor) === mapFloor);

      els.app.innerHTML = `
        <section class="hero">
          <h1>Live occupancy</h1>
          <p>Who is parked where — plate, driver, check-in and check-out.</p>
        </section>
        ${adminToolsNav("live")}
        <div class="callout">
          Check drivers in/out on <a href="#/gate" data-link><strong>Gate scan</strong></a>.
          Slot tools: <a href="#/admin/maintenance" data-link>Maintenance</a> ·
          <a href="#/admin/slots" data-link>Add slot</a>.
        </div>
        <div class="panel">
          <h2>Dashboard</h2>
          <div class="stats">
            ${[
              ["Total slots", stats.total_slots],
              ["Available", stats.available_slots],
              ["Occupied", stats.occupied_slots],
              ["Maintenance", stats.maintenance_slots],
              ["Active bookings", stats.active_reservations],
              ["Completed", stats.completed_reservations],
              ["Expired", stats.expired_reservations],
              ["Revenue ₹", stats.total_revenue],
            ].map(([label, value]) => `
              <div class="stat"><div class="n">${value}</div><div class="l">${label}</div></div>
            `).join("")}
          </div>
        </div>

        <div class="panel lot-panel" style="margin-top:1rem">
          <h2>Occupancy map</h2>
          <div class="lot-tabs" role="tablist">
            <button type="button" class="lot-tab ${mapFloor === 1 ? "active" : ""}" data-floor="1">
              Floor 1 · Two-wheelers
            </button>
            <button type="button" class="lot-tab ${mapFloor === 2 ? "active" : ""}" data-floor="2">
              Floor 2 · Four-wheelers
            </button>
          </div>
          ${lotLegendHtml(openOnFloor)}
          <div id="admin-lot-map">
            ${renderFloorMap(slots, mapFloor, { selectable: false })}
          </div>
        </div>

        <div class="grid-2 equal" style="margin-top:1rem">
          <div class="panel">
            <h2>Bay detail</h2>
            <div id="occ-focus">${occupancyDetailHtml(focus)}</div>
          </div>
          <div class="panel">
            <h2>Live on Floor ${mapFloor}</h2>
            <div class="list occ-list">
              ${floorLive.length ? floorLive.map((o) => `
                <button type="button" class="occ-row ${focusSlotId === o.slot_id ? "active" : ""}" data-focus="${o.slot_id}">
                  <span class="occ-row-main">
                    <strong>${o.slot_number}</strong>
                    <span class="occ-plate-sm">${o.vehicle_number || (o.held ? "Held" : "—")}</span>
                  </span>
                  <span class="occ-row-meta">
                    <span class="badge ${badgeClass(o.booking_status || o.display_status)}">${statusLabel(o.booking_status || o.display_status)}</span>
                    <span class="meta">${o.check_in_time ? `In ${formatWhen(o.check_in_time)}` : formatWhen(o.reservation_start)}</span>
                  </span>
                </button>
              `).join("") : `<p class="empty">No active vehicles or holds on this floor.</p>`}
            </div>
          </div>
        </div>
      `;

      document.querySelectorAll(".lot-tab").forEach((tab) => {
        tab.onclick = () => {
          mapFloor = Number(tab.dataset.floor);
          paint();
        };
      });

      document.querySelectorAll("#admin-lot-map .bay").forEach((btn) => {
        btn.disabled = false;
        btn.style.cursor = "pointer";
        btn.onclick = () => {
          focusSlotId = Number(btn.dataset.slotId);
          paint();
          document.getElementById("occ-focus")?.scrollIntoView({ behavior: "smooth", block: "nearest" });
        };
      });

      document.querySelectorAll("[data-focus]").forEach((btn) => {
        btn.onclick = () => {
          focusSlotId = Number(btn.dataset.focus);
          paint();
        };
      });
    };

    paint();
  } catch (err) {
    els.app.innerHTML = `<div class="panel"><p class="empty">${err.message}</p></div>`;
  }
}

function adminToolsNav(active) {
  const items = [
    ["live", "#/admin", "Live occupancy"],
    ["maintenance", "#/admin/maintenance", "Maintenance"],
    ["add-slot", "#/admin/slots", "Add slot"],
  ];
  return `
    <nav class="admin-subnav" aria-label="Slot tools">
      ${items.map(([key, href, label]) => `
        <a href="${href}" data-link class="${active === key ? "active" : ""}">${label}</a>
      `).join("")}
    </nav>
  `;
}

async function viewAdminMaintenance() {
  if (!isAdmin()) {
    location.hash = "#/home";
    return;
  }
  setActiveNav("maintenance");
  els.app.innerHTML = `<div class="panel"><p class="empty">Loading slots…</p></div>`;
  try {
    let slots = await api("/parking-slots/");
    let mapFloor = 1;

    const paint = () => {
      const floorSlots = slots.filter((s) => Number(s.floor) === mapFloor);
      els.app.innerHTML = `
        <section class="hero">
          <h1>Maintenance</h1>
          <p>Mark bays unavailable for cleaning or repair. Occupied bays can’t be put in maintenance.</p>
        </section>
        ${adminToolsNav("maintenance")}
        <div class="panel">
          <div class="lot-tabs" role="tablist">
            <button type="button" class="lot-tab ${mapFloor === 1 ? "active" : ""}" data-floor="1">
              Floor 1 · Two-wheelers
            </button>
            <button type="button" class="lot-tab ${mapFloor === 2 ? "active" : ""}" data-floor="2">
              Floor 2 · Four-wheelers
            </button>
          </div>
          <div class="list lot-maint-list">
            ${floorSlots.map((s) => `
              <div class="item compact-item">
                <strong>${s.slot_number}</strong>
                <span class="badge ${badgeClass(s.status)}">${statusLabel(s.status)}</span>
                <button class="btn small ghost" data-maint="${s.id}" data-enable="${String(s.status).toLowerCase() !== "maintenance"}">
                  ${String(s.status).toLowerCase() === "maintenance" ? "Clear" : "Maintain"}
                </button>
              </div>
            `).join("")}
          </div>
        </div>
      `;

      document.querySelectorAll(".lot-tab").forEach((tab) => {
        tab.onclick = () => {
          mapFloor = Number(tab.dataset.floor);
          paint();
        };
      });

      els.app.querySelectorAll("[data-maint]").forEach((btn) => {
        btn.onclick = async () => {
          try {
            await api(
              `/parking-slots/${btn.dataset.maint}/maintenance?enable=${btn.dataset.enable}`,
              { method: "PATCH" }
            );
            toast("Slot updated");
            slots = await api("/parking-slots/");
            paint();
          } catch (err) {
            toast(err.message, true);
          }
        };
      });
    };

    paint();
  } catch (err) {
    els.app.innerHTML = `<div class="panel"><p class="empty">${err.message}</p></div>`;
  }
}

async function viewAdminAddSlot() {
  if (!isAdmin()) {
    location.hash = "#/home";
    return;
  }
  setActiveNav("add-slot");
  els.app.innerHTML = `<div class="panel"><p class="empty">Loading…</p></div>`;
  try {
    const slots = await api("/parking-slots/");
    const counts = {
      1: slots.filter((s) => Number(s.floor) === 1).length,
      2: slots.filter((s) => Number(s.floor) === 2).length,
    };

    els.app.innerHTML = `
      <section class="hero">
        <h1>Add slot</h1>
        <p>Create a new bay. Floor 1 is bikes; Floor 2 is cars / SUV / EV.</p>
      </section>
      ${adminToolsNav("add-slot")}
      <div class="grid-2 equal">
        <form class="panel" id="slot-form">
          <h2>New bay</h2>
          <div class="form-error" aria-live="polite"></div>
          <label>Slot number<input name="slot_number" required placeholder="B1-51 or C2-51" /></label>
          <label>Floor
            <select name="floor" id="admin-floor">
              <option value="1">1 · Two-wheeler</option>
              <option value="2">2 · Four-wheeler</option>
            </select>
          </label>
          <label>Vehicle type
            <select name="vehicle_type" id="admin-vtype">
              <option value="bike">Bike</option>
            </select>
          </label>
          <label>Price / hour<input name="price_per_hour" type="number" step="0.01" required value="10" /></label>
          <p class="meta">Drivers are billed by stay tier (₹10 / ₹20 / ₹30), not this hourly field. Kept for slot records.</p>
          <button class="btn" type="submit">Create slot</button>
        </form>
        <div class="panel">
          <h2>Current layout</h2>
          <div class="stats">
            <div class="stat"><div class="n">${counts[1]}</div><div class="l">Floor 1 bays</div></div>
            <div class="stat"><div class="n">${counts[2]}</div><div class="l">Floor 2 bays</div></div>
            <div class="stat"><div class="n">${slots.length}</div><div class="l">Total</div></div>
          </div>
          <p class="meta" style="margin-top:1rem">Use Maintenance to close a bay temporarily. Deleting slots isn’t offered here while bookings may exist.</p>
        </div>
      </div>
    `;

    const floorSelect = document.getElementById("admin-floor");
    const typeSelect = document.getElementById("admin-vtype");
    const priceInput = document.querySelector('#slot-form [name="price_per_hour"]');
    const syncAdminTypes = () => {
      const floor = Number(floorSelect.value);
      if (floor === 1) {
        typeSelect.innerHTML = `<option value="bike">Bike</option>`;
      } else {
        typeSelect.innerHTML = `
          <option value="car">Car</option>
          <option value="suv">SUV</option>
          <option value="ev">EV</option>
        `;
      }
        priceInput.value = "10";
      };
      floorSelect.onchange = syncAdminTypes;
      syncAdminTypes();

    document.getElementById("slot-form").onsubmit = async (e) => {
      e.preventDefault();
      const form = e.target;
      clearFormMessage(form);
      const fd = new FormData(form);
      try {
        await api("/parking-slots/", {
          method: "POST",
          body: {
            slot_number: fd.get("slot_number"),
            floor: Number(fd.get("floor")),
            vehicle_type: fd.get("vehicle_type"),
            price_per_hour: fd.get("price_per_hour"),
          },
        });
        toast("Slot created");
        viewAdminAddSlot();
      } catch (err) {
        setFormMessage(form, err.message, "error");
      }
    };
  } catch (err) {
    els.app.innerHTML = `<div class="panel"><p class="empty">${err.message}</p></div>`;
  }
}

async function viewAllBookings() {
  if (!isAdmin()) {
    location.hash = "#/home";
    return;
  }
  setActiveNav("bookings");
  els.app.innerHTML = `<div class="panel"><p class="empty">Loading bookings…</p></div>`;
  try {
    const list = await api("/reservations/all");
    els.app.innerHTML = `
      <section class="hero">
        <h1>All bookings</h1>
        <p>Every reservation across users — for monitoring and support.</p>
      </section>
      <div class="single">
        <div class="panel">
          <div class="list">
            ${list.length ? list.map((r) => `
              <div class="item">
                <strong>${r.slot_number}</strong>
                <div class="meta">${r.vehicle_number} · ${statusLabel(r.vehicle_type)} · Floor ${r.floor}</div>
                <div class="meta">Window ${formatWhen(r.reservation_start)} → ${formatWhen(r.reservation_end)}</div>
                <div class="meta">Check-in ${r.check_in_time ? formatWhen(r.check_in_time) : "—"} · Check-out ${r.check_out_time ? formatWhen(r.check_out_time) : "—"}</div>
                <span class="badge ${badgeClass(r.status)}">${statusLabel(r.status)}</span>
                ${paymentBadge(r)}
                ${r.total_amount != null ? `<span class="meta">₹${money(r.total_amount)}</span>` : ""}
              </div>
            `).join("") : `<p class="empty">No bookings yet.</p>`}
          </div>
        </div>
      </div>
    `;
  } catch (err) {
    els.app.innerHTML = `<div class="panel"><p class="empty">${err.message}</p></div>`;
  }
}

async function render() {
  const { path, params } = route();

  // Public checkout page (opened from payment QR — no login required)
  if (path.startsWith("/pay")) {
    await refreshMe().catch(() => {});
    return viewPay(params);
  }

  await refreshMe();

  if (!state.token) {
    if (path !== "/" && path !== "/home" && path !== "/login") {
      location.hash = "#/login";
      return;
    }
    return viewAuth();
  }

  if (!state.user) {
    els.nav.hidden = true;
    els.userChip.hidden = true;
    els.app.innerHTML = `
      <div class="panel" style="max-width:420px;margin:2rem auto">
        <h2>Can't reach ParkEase</h2>
        <p class="meta">Your session is still saved. Check the server, then retry.</p>
        <div class="row" style="margin-top:1rem">
          <button type="button" class="btn" id="retry-session">Retry</button>
          <button type="button" class="btn ghost" id="force-logout">Log out</button>
        </div>
      </div>
    `;
    document.getElementById("retry-session").onclick = () => render();
    document.getElementById("force-logout").onclick = () => {
      setAuth("", null);
      location.hash = "#/login";
      viewAuth("login");
    };
    return;
  }

  const admin = isAdmin();
  const userOnly = ["/home", "/vehicles", "/book", "/slots", "/reservations"];
  const adminOnly = ["/gate", "/admin", "/bookings"];

  if (admin && (path === "/" || path === "/login" || pathMatchesAny(path, userOnly))) {
    location.hash = "#/gate";
    return;
  }
  if (!admin && pathMatchesAny(path, adminOnly)) {
    location.hash = "#/home";
    return;
  }
  if (!admin && (path === "/" || path === "/login")) {
    location.hash = "#/home";
    return;
  }

  if (pathMatches(path, "/vehicles")) return viewVehicles();
  if (pathMatches(path, "/book") || pathMatches(path, "/slots")) return viewBook();
  if (pathMatches(path, "/reservations")) return viewReservations(params);
  if (pathMatches(path, "/gate")) return viewGate();
  if (pathMatches(path, "/bookings")) return viewAllBookings();
  if (pathMatches(path, "/admin/maintenance")) return viewAdminMaintenance();
  if (pathMatches(path, "/admin/slots")) return viewAdminAddSlot();
  if (pathMatches(path, "/admin")) return viewAdmin();
  return viewHome();
}

els.logoutBtn.onclick = () => {
  setAuth("", null);
  toast("Logged out");
  if ((location.hash || "").replace(/^#/, "").split("?")[0] === "/login") {
    viewAuth("login");
  } else {
    location.hash = "#/login";
  }
};

window.addEventListener("hashchange", render);
render();
