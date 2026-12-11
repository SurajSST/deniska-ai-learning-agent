const loginPanel = document.querySelector("#login-panel"), settingsPanel = document.querySelector("#settings-panel");
const loginForm = document.querySelector("#login-form"), settingsForm = document.querySelector("#settings-form");
const notice = document.querySelector("#notice");
const auditPanel = document.querySelector("#audit-panel"), auditList = document.querySelector("#audit-list");
const devicePanel = document.querySelector("#device-panel"), deviceList = document.querySelector("#device-list");
let csrfToken = "";

function showNotice(message, isError = false) {
  notice.textContent = message;
  notice.classList.toggle("error", isError);
}

async function request(url, options = {}) {
  const headers = new Headers(options.headers || {});
  if (options.body) headers.set("Content-Type", "application/json");
  if (csrfToken && options.method && options.method !== "GET") {
    headers.set("X-CSRF-Token", csrfToken);
  }
  const response = await fetch(url, {
    ...options,
    headers,
    credentials: "same-origin",
    cache: "no-store",
  });
  if (!response.ok) {
    let message = "Request failed.";
    try {
      const body = await response.json();
      message = body.detail || message;
    } catch {}
    throw new Error(message);
  }
  return response.status === 204 ? null : response.json();
}

function useSettings(value) {
  for (const [key, item] of Object.entries(value)) {
    const field = settingsForm.elements.namedItem(key);
    if (field) field.value = item;
  }
}

async function showConsole() {
  const data = await request("/api/v1/admin/settings");
  csrfToken = data.csrf_token;
  useSettings(data.settings);
  const devices = await request("/api/v1/admin/devices");
  deviceList.replaceChildren();
  if (!devices.devices.length) {
    const empty = document.createElement("li");
    empty.textContent = "No Raspberry Pi runtime heartbeat received yet.";
    deviceList.append(empty);
  } else {
    for (const device of devices.devices) {
      const item = document.createElement("li");
      const title = document.createElement("strong");
      title.textContent = device.platform === "raspberry_pi_4" ? "Raspberry Pi 4 · " : "Legacy device · ";
      title.textContent += device.hostname || device.device_id;
      const details = document.createElement("span");
      const version = device.software_version || device.firmware_version || "version not reported";
      const uptime = Number.isInteger(device.uptime_seconds) ? Math.floor(device.uptime_seconds / 60) + " min uptime" : "uptime unknown";
      details.textContent = " · " + version + " · " + uptime + " · last seen " + new Date(device.last_seen_at * 1000).toLocaleString();
      item.append(title, details);
      deviceList.append(item);
    }
  }
  devicePanel.hidden = false;
  const audit = await request("/api/v1/admin/audit");
  auditList.replaceChildren(...audit.events.map((event) => {
    const item = document.createElement("li");
    item.textContent = new Date(event.created_at * 1000).toLocaleString() + " · " + event.action;
    return item;
  }));
  auditPanel.hidden = false;
  loginPanel.hidden = true;
  settingsPanel.hidden = false;
}

loginForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = new FormData(loginForm);
  try {
    await request("/api/v1/admin/auth/login", {
      method: "POST",
      body: JSON.stringify({
        username: form.get("username"),
        password: form.get("password"),
      }),
    });
    loginForm.reset();
    await showConsole();
    showNotice("Signed in.");
  } catch (error) {
    showNotice(error.message, true);
  }
});

settingsForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const data = Object.fromEntries(new FormData(settingsForm).entries());
  data.context_limit = Number(data.context_limit);
  try {
    const saved = await request("/api/v1/admin/settings", {
      method: "PUT",
      body: JSON.stringify(data),
    });
    useSettings(saved);
    showNotice("Settings saved on this server.");
  } catch (error) {
    showNotice(error.message, true);
  }
});

document.querySelector("#logout-button").addEventListener("click", async () => {
  try {
    await request("/api/v1/admin/auth/logout", { method: "POST" });
    csrfToken = "";
    settingsPanel.hidden = true;
    auditPanel.hidden = true;
    devicePanel.hidden = true;
    loginPanel.hidden = false;
    showNotice("Signed out.");
  } catch (error) {
    showNotice(error.message, true);
  }
});

showConsole()
  .then(() => showNotice("Signed in."))
  .catch(() => {
    loginPanel.hidden = false;
    settingsPanel.hidden = true;
    auditPanel.hidden = true;
    devicePanel.hidden = true;
  });
