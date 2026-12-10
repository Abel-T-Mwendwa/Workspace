(() => {
  const header = document.querySelector("#app-header");
  if (!header) return;

  let activeController = null;
  let navigationId = 0;
  let activePageInit = Promise.resolve();
  let pageBodyClasses = new Set(
    [...document.body.classList].filter((name) => name !== "app-ready")
  );

  function isAppEntry(script) {
    if (!script.src) return false;
    const source = new URL(script.src, location.href);
    return source.origin === location.origin && /\/js\/app\.js$/.test(source.pathname);
  }

  async function executeContentScripts(content) {
    for (const script of [...content.querySelectorAll("script")]) {
      if (isAppEntry(script)) {
        script.remove();
        continue;
      }

      const replacement = document.createElement("script");
      for (const attribute of script.attributes) {
        replacement.setAttribute(attribute.name, attribute.value);
      }
      if (replacement.type === "module" && replacement.src) {
        const source = new URL(replacement.src, location.href);
        source.searchParams.set("v", Date.now().toString());
        replacement.src = source.href;
      }
      replacement.textContent = script.textContent;

      if (replacement.src) {
        await new Promise((resolve, reject) => {
          replacement.addEventListener("load", resolve, { once: true });
          replacement.addEventListener("error", () => reject(new Error(`Could not load ${replacement.src}`)), { once: true });
          script.replaceWith(replacement);
        });
      } else {
        script.replaceWith(replacement);
      }
    }
  }

  function syncPageMetadata(parsed, url) {
    document.title = parsed.title;
    document.body.dataset.page = url.pathname.split("/").pop();

    for (const className of pageBodyClasses) {
      document.body.classList.remove(className);
    }
    pageBodyClasses = new Set(
      [...parsed.body.classList].filter((name) => name !== "app-ready")
    );
    for (const className of pageBodyClasses) {
      document.body.classList.add(className);
    }
  }

  async function navigate(url, { push = true } = {}) {
    const requestId = ++navigationId;
    if (activeController) activeController.abort();
    const controller = new AbortController();
    activeController = controller;

    try {
      if (!window.workspaceApp || !window.workspaceApp.canNavigateTo(url.href)) return;
      document.querySelector("#app-content")?.classList.add("is-loading", "is-navigating");

      const response = await fetch(url.href, {
        signal: controller.signal,
        credentials: "same-origin"
      });
      if (!response.ok) throw new Error(`Navigation failed: ${response.status}`);
      const source = await response.text();
      const parsed = new DOMParser().parseFromString(source, "text/html");
      const incoming = parsed.querySelector("#app-content");
      const current = document.querySelector("#app-content");
      if (!incoming || !current) throw new Error("Page content container is missing.");
      await activePageInit;
      if (requestId !== navigationId) return;
      if (!window.workspaceApp.canNavigateTo(url.href)) return;

      const content = document.importNode(incoming, true);
      content.classList.add("is-loading", "is-navigating");
      window.dispatchEvent(new Event("page:leave"));
      current.replaceWith(content);
      syncPageMetadata(parsed, url);
      if (!window.workspaceApp.updateNavigation(url.href)) {
        throw new Error("Navigation target is not available for this account.");
      }
      if (push) history.pushState({ shell: true }, "", url.href);
      window.scrollTo(0, 0);

      activePageInit = (async () => {
        await executeContentScripts(content);
        if (requestId !== navigationId) return;
        await window.workspaceApp.initPage();
      })();
      await activePageInit;
    } catch (error) {
      if (controller.signal.aborted || requestId !== navigationId) return;
      console.error("[shell] fallback", url, error);
      location.href = url.href;
    } finally {
      if (requestId === navigationId) {
        document.querySelector("#app-content")?.classList.remove("is-loading", "is-navigating");
      }
      if (activeController === controller) activeController = null;
    }
  }

  header.addEventListener("click", (event) => {
    if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey
      || event.shiftKey || event.altKey) return;
    const anchor = event.target instanceof Element
      ? event.target.closest("a.portal-tab") : null;
    if (!anchor || !header.contains(anchor) || anchor.hasAttribute("target")) return;
    const url = new URL(anchor.href, location.href);
    if (url.origin !== location.origin) return;
    event.preventDefault();
    void navigate(url);
  });

  window.addEventListener("popstate", () => {
    void navigate(new URL(location.href), { push: false });
  });
})();
