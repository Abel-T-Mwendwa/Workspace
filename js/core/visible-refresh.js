import { toast } from "../ui/toast.js";

let visibleRefreshTimer = null;
let visibleRefreshStop = null;

export function startVisibleRefresh(callback, options = {}) {
  if (visibleRefreshStop) return visibleRefreshStop;
  const intervalMs = options.intervalMs ?? 30000;
  const visibilityMinAgeMs = options.visibilityMinAgeMs ?? 0;
  let lastRefreshCompletedAt = Date.now();
  let refreshing = false;
  const lastRefreshAt = options.lastRefreshAt || (() => lastRefreshCompletedAt);
  const refresh = (visibilityReturn = false) => {
    if (document.hidden || refreshing) return;
    if (visibilityReturn && Date.now() - lastRefreshAt() < visibilityMinAgeMs) return;
    refreshing = true;
    Promise.resolve().then(callback).then(() => {
      lastRefreshCompletedAt = Date.now();
    }).catch((error) => {
      toast(error.message || "Could not refresh this list.", "error");
    }).finally(() => {
      refreshing = false;
    });
  };
  const timer = window.setInterval(() => {
    refresh();
  }, intervalMs);
  visibleRefreshTimer = timer;
  const onVisibilityChange = () => {
    if (!document.hidden) refresh(true);
  };
  const stop = () => {
    if (visibleRefreshTimer === timer) visibleRefreshTimer = null;
    window.clearInterval(timer);
    document.removeEventListener("visibilitychange", onVisibilityChange);
    window.removeEventListener("pagehide", stop);
    if (visibleRefreshStop === stop) visibleRefreshStop = null;
  };
  visibleRefreshStop = stop;
  document.addEventListener("visibilitychange", onVisibilityChange);
  window.addEventListener("pagehide", stop, { once: true });
  return stop;
}
