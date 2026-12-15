const productionConfig = {
  supabaseUrl: "https://khfuyuybzcoujdksssrh.supabase.co",
  supabaseAnonKey: "sb_publishable_nU01uqUoxhqzInoPxxhXxw_Z-tGodto"
};

const localHosts = ["localhost", "127.0.0.1"];
const githubPagesHost = "abel-t-mwendwa.github.io";
const stagingProjectRef = "smbwekjmqpmmgppitjpy";
const localEnvironmentKey = "workspace-config";
const hostname = window.location.hostname.toLowerCase();

function showConfigMessage(message, color) {
  const show = () => {
    const notice = document.createElement("div");
    notice.textContent = message;
    notice.style.cssText = `position:fixed;inset:0;z-index:2147483647;display:grid;place-items:center;padding:24px;background:#fff;color:${color};font:600 16px/1.5 sans-serif;text-align:center`;
    document.body.append(notice);
  };
  if (document.body) show();
  else document.addEventListener("DOMContentLoaded", show, { once: true });
}

function blockWorkspaceConfig(message) {
  window.APP_CONFIG = {};
  window.APP_CONFIG_BLOCKED = true;
  showConfigMessage(message, "#8b1e1e");
}

function showEnvironmentBadge(label, background) {
  const badge = document.createElement("div");
  badge.textContent = label;
  badge.style.cssText = `position:fixed;top:8px;right:8px;z-index:2147483647;padding:4px 8px;border-radius:4px;background:${background};color:#fff;font:600 11px/1.2 sans-serif;letter-spacing:.08em`;
  const show = () => document.body.append(badge);
  if (document.body) show();
  else document.addEventListener("DOMContentLoaded", show, { once: true });
}

window.resolveWorkspaceConfig = function resolveWorkspaceConfig() {
  const config = window.APP_CONFIG;
  let configUrl;
  try {
    configUrl = new URL(config?.supabaseUrl);
  } catch {
    configUrl = null;
  }
  const validStagingConfig = config
    && typeof config.supabaseUrl === "string"
    && config.supabaseUrl.trim()
    && typeof config.supabaseAnonKey === "string"
    && config.supabaseAnonKey.trim()
    && configUrl?.origin === `https://${stagingProjectRef}.supabase.co`
    && configUrl.pathname === "/"
    && !configUrl.search
    && !configUrl.hash;

  if (!validStagingConfig) {
    blockWorkspaceConfig("Staging config missing or invalid. Refusing to connect.");
    return;
  }

  window.APP_CONFIG_BLOCKED = false;
  showEnvironmentBadge("STAGING", "#263b76");
};

function loadStagingConfig() {
  window.APP_CONFIG = {};
  window.APP_CONFIG_BLOCKED = true;
  document.write('<script src="config.staging.local.js"><\/script>');
  document.write('<script>window.resolveWorkspaceConfig();<\/script>');
}

if (localHosts.includes(hostname)) {
  let useStaging = window.location.port !== "8082";
  if (!useStaging) {
    try {
      const requestedConfig = new URLSearchParams(window.location.search).get(localEnvironmentKey);
      if (requestedConfig === "staging") {
        window.sessionStorage.setItem(localEnvironmentKey, "staging");
      } else if (requestedConfig === "production") {
        window.sessionStorage.removeItem(localEnvironmentKey);
      }
      useStaging = window.sessionStorage.getItem(localEnvironmentKey) === "staging";
    } catch (error) {
      console.error("Could not read the localhost environment selection.", error);
      blockWorkspaceConfig("Could not read the localhost environment selection. Refusing to connect.");
    }
  }

  if (!window.APP_CONFIG_BLOCKED) {
    if (useStaging) {
      loadStagingConfig();
    } else {
      window.APP_CONFIG = productionConfig;
      window.APP_CONFIG_BLOCKED = false;
      showEnvironmentBadge("LIVE DATA", "#b42318");
    }
  }
} else if (hostname === githubPagesHost && window.location.protocol === "https:") {
  window.APP_CONFIG = productionConfig;
  window.APP_CONFIG_BLOCKED = false;
} else {
  blockWorkspaceConfig("Unrecognized host. Refusing to connect to production.");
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
