const productionConfig = {
  supabaseUrl: "https://khfuyuybzcoujdksssrh.supabase.co",
  supabaseAnonKey: "sb_publishable_nU01uqUoxhqzInoPxxhXxw_Z-tGodto"
};

const isLocalhost = ["localhost", "127.0.0.1"].includes(window.location.hostname);

window.resolveWorkspaceConfig = function resolveWorkspaceConfig() {
  const config = window.APP_CONFIG;
  const missingConfig = !config
    || typeof config.supabaseUrl !== "string"
    || !config.supabaseUrl.trim()
    || typeof config.supabaseAnonKey !== "string"
    || !config.supabaseAnonKey.trim();
  const errorMessage = missingConfig
    ? "Staging config missing. Refusing to use production on localhost."
    : config.supabaseUrl.includes("khfuyuybzcoujdksssrh")
      ? "Localhost is pointed at production. Blocked."
      : "";

  if (errorMessage) {
    window.APP_CONFIG = {};
    window.APP_CONFIG_BLOCKED = true;
    const showError = () => {
      const error = document.createElement("div");
      error.textContent = errorMessage;
      error.style.cssText = "position:fixed;inset:0;z-index:2147483647;display:grid;place-items:center;padding:24px;background:#fff;color:#8b1e1e;font:600 16px/1.5 sans-serif;text-align:center";
      document.body.append(error);
    };
    if (document.body) showError();
    else document.addEventListener("DOMContentLoaded", showError, { once: true });
    return;
  }

  window.APP_CONFIG_BLOCKED = false;
  const badge = document.createElement("div");
  badge.textContent = "STAGING";
  badge.style.cssText = "position:fixed;top:8px;right:8px;z-index:2147483647;padding:4px 8px;border-radius:4px;background:#263b76;color:#fff;font:600 11px/1.2 sans-serif;letter-spacing:.08em";
  const showBadge = () => document.body.append(badge);
  if (document.body) showBadge();
  else document.addEventListener("DOMContentLoaded", showBadge, { once: true });
};

if (isLocalhost) {
  // Localhost always selects staging and never inherits production config.
  window.APP_CONFIG = {};
  window.APP_CONFIG_BLOCKED = true;
  document.write('<script src="config.staging.local.js"><\/script>');
  document.write('<script>window.resolveWorkspaceConfig();<\/script>');
} else {
  window.APP_CONFIG = productionConfig;
  window.APP_CONFIG_BLOCKED = false;
}

window.createEgressDebugFetch = function createEgressDebugFetch() {
  let enabled = false;
  try {
    enabled = window.localStorage.getItem("debugEgress") === "1";
  } catch (error) {
    console.warn("Could not read the debugEgress setting; Supabase read logging is disabled.", error);
  }
  if (!enabled) return window.fetch;

  const fetchRequest = window.fetch.bind(window);
  return async (input, init) => {
    const response = await fetchRequest(input, init);
    const requestUrl = input instanceof Request
      ? new URL(input.url)
      : new URL(input, window.location.href);
    const method = String(init?.method || input.method || "GET").toUpperCase();
    const tableMatch = requestUrl.pathname.match(/\/rest\/v1\/([^/]+)\/?$/);
    if (!["GET", "HEAD"].includes(method) || !tableMatch || tableMatch[1] === "rpc") return response;

    const table = decodeURIComponent(tableMatch[1]);
    const contentRange = response.headers.get("content-range");
    const totalRows = contentRange?.split("/")[1];
    const readLog = (rows) => console.info("[debugEgress]", {
      table,
      rows,
      totalRows: totalRows && totalRows !== "*" ? Number(totalRows) : null,
      status: response.status,
      timestamp: new Date().toISOString()
    });
    if (method === "HEAD" || !response.ok) {
      readLog(0);
      return response;
    }

    void response.clone().json().then((data) => {
      readLog(Array.isArray(data) ? data.length : data == null ? 0 : 1);
    }).catch((error) => {
      console.warn(`[debugEgress] Could not count rows for ${table}.`, error);
    });
    return response;
  };
};
