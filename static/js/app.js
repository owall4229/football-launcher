const routeGrid = document.getElementById("route-grid");
const activeRouteName = document.getElementById("active-route-name");
const activeRouteDetails = document.getElementById("active-route-details");
const btnReset = document.getElementById("btn-reset");
const toast = document.getElementById("toast");

const statDistance = document.getElementById("stat-distance");
const statSpeed = document.getElementById("stat-speed");
const statThrowTime = document.getElementById("stat-throwtime");
const statState = document.getElementById("stat-state");
const statStateCard = document.getElementById("stat-state");

const statusTracker = document.getElementById("status-tracker");
const statusArduino = document.getElementById("status-arduino");
const statusCamera = document.getElementById("status-camera");

let routes = {};
let currentRouteKey = null;
let toastTimeout = null;

function showToast(message, type = "default") {
  toast.textContent = message;
  toast.classList.remove("toast--success", "toast--error", "is-visible");
  if (type === "success") toast.classList.add("toast--success");
  if (type === "error") toast.classList.add("toast--error");
  requestAnimationFrame(() => toast.classList.add("is-visible"));
  clearTimeout(toastTimeout);
  toastTimeout = setTimeout(() => toast.classList.remove("is-visible"), 1800);
}

function setStatusPill(pill, state) {
  pill.classList.remove("status-pill--ok", "status-pill--warn", "status-pill--err");
  if (state === "ok") pill.classList.add("status-pill--ok");
  if (state === "warn") pill.classList.add("status-pill--warn");
  if (state === "err") pill.classList.add("status-pill--err");
}

function formatDistance(ft) {
  if (ft === null || ft === undefined || Number.isNaN(ft)) return "—";
  return ft.toFixed(1);
}

function formatSpeed(ftPerSec) {
  if (ftPerSec === null || ftPerSec === undefined || Number.isNaN(ftPerSec))
    return "—";
  return ftPerSec.toFixed(2);
}

function formatThrowTime(s) {
  if (s === null || s === undefined || Number.isNaN(s)) return "—";
  if (s < 0) return "0.00";
  return s.toFixed(2);
}

function renderRoutes() {
  routeGrid.innerHTML = "";
  const keys = Object.keys(routes);
  if (keys.length === 0) {
    routeGrid.innerHTML = `
      <div class="route-card">
        <div class="route-card__name">No routes found</div>
        <div class="route-detail__value">Add routes to config.json</div>
      </div>
    `;
    return;
  }

  keys.forEach((key) => {
    const r = routes[key];
    const card = document.createElement("button");
    card.className = "route-card";
    card.dataset.route = key;
    if (key === currentRouteKey) card.classList.add("is-active");

    const dist = r.catch_point_ft
      ? Math.hypot(
          (r.catch_point_ft[0] || 0) - (r.launcher_pos_ft?.[0] || 0),
          (r.catch_point_ft[1] || 0) - (r.launcher_pos_ft?.[1] || 0)
        )
      : 0;

    card.innerHTML = `
      <div class="route-card__header">
        <div class="route-card__name">${r.name || key}</div>
        <div class="route-card__badge">Active</div>
      </div>
      <div class="route-card__details">
        <div class="route-detail">
          <div class="route-detail__label">Catch point</div>
          <div class="route-detail__value">(${(r.catch_point_ft || [0,0])[0].toFixed(
            1
          )}, ${(r.catch_point_ft || [0,0])[1].toFixed(1)}) ft</div>
        </div>
        <div class="route-detail">
          <div class="route-detail__label">Approx. distance</div>
          <div class="route-detail__value">${dist.toFixed(1)} ft</div>
        </div>
        <div class="route-detail">
          <div class="route-detail__label">T-flight</div>
          <div class="route-detail__value">${(r.t_flight_s || 0).toFixed(2)} s</div>
        </div>
        <div class="route-detail">
          <div class="route-detail__label">Offset</div>
          <div class="route-detail__value">${r.trigger_offset_ms || 0} ms</div>
        </div>
      </div>
    `;

    card.addEventListener("click", async () => {
      try {
        const res = await fetch("/api/route", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ route: key }),
        });
        if (!res.ok) throw new Error("Failed to select route");
        const data = await res.json();
        currentRouteKey = data.active_route;
        renderRoutes();
        updateActiveRoute();
        showToast(`Route selected: ${routes[key]?.name || key}`, "success");
      } catch (e) {
        console.error(e);
        showToast("Could not select route", "error");
      }
    });

    routeGrid.appendChild(card);
  });
}

function updateActiveRoute() {
  if (!currentRouteKey || !routes[currentRouteKey]) {
    activeRouteName.textContent = "No route selected";
    activeRouteDetails.textContent = "Select a route to get started";
    btnReset.disabled = true;
    return;
  }
  const r = routes[currentRouteKey];
  activeRouteName.textContent = r.name || currentRouteKey;
  const dist = r.catch_point_ft
    ? Math.hypot(
        (r.catch_point_ft[0] || 0) - (r.launcher_pos_ft?.[0] || 0),
        (r.catch_point_ft[1] || 0) - (r.launcher_pos_ft?.[1] || 0)
      )
    : 0;
  activeRouteDetails.textContent = `${dist.toFixed(1)} ft • T-flight ${(r.t_flight_s || 0).toFixed(2)} s • Offset ${r.trigger_offset_ms || 0} ms`;
  btnReset.disabled = false;
}

async function loadConfig() {
  try {
    const res = await fetch("/api/config");
    if (!res.ok) throw new Error("Failed to load config");
    const data = await res.json();
    routes = data.routes || {};
    currentRouteKey = data.active_route || null;
    renderRoutes();
    updateActiveRoute();
  } catch (e) {
    console.error(e);
    showToast("Failed to load routes", "error");
  }
}

async function loadStatus() {
  try {
    const res = await fetch("/api/status");
    if (!res.ok) return;
    const s = await res.json();

    // Status pills
    setStatusPill(statusTracker, s.tracker_running ? "ok" : "warn");
    setStatusPill(statusArduino, s.arduino_connected ? "ok" : "warn");
    setStatusPill(statusCamera, s.camera_open ? "ok" : "warn");

    // Stats
    statDistance.textContent = formatDistance(s.distance_ft);
    statSpeed.textContent = formatSpeed(s.speed_ft_s);
    statThrowTime.textContent = formatThrowTime(s.time_until_throw_s);

    // State
    statStateCard.classList.remove("stat-card--fired", "stat-card--armed");
    if (s.state === "fired") {
      statState.textContent = "Fired – ready to reset";
      statStateCard.classList.add("stat-card--fired");
    } else if (s.state === "armed") {
      statState.textContent = "Armed – waiting for trigger";
      statStateCard.classList.add("stat-card--armed");
    } else {
      statState.textContent = "Waiting";
    }

    if (s.active_route && s.active_route !== currentRouteKey) {
      currentRouteKey = s.active_route;
      renderRoutes();
      updateActiveRoute();
    }
  } catch (e) {
    console.error(e);
  }
}

btnReset.addEventListener("click", async () => {
  try {
    const res = await fetch("/api/reset", { method: "POST" });
    if (!res.ok) throw new Error("Reset failed");
    showToast("Rep reset", "success");
  } catch (e) {
    console.error(e);
    showToast("Reset failed", "error");
  }
});

loadConfig();
loadStatus();
setInterval(loadStatus, 250);