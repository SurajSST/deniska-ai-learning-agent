(function () {
  const isStandalone = () =>
    window.matchMedia("(display-mode: standalone)").matches ||
    window.matchMedia("(display-mode: fullscreen)").matches ||
    window.navigator.standalone === true;
  const installButtons = () => Array.from(document.querySelectorAll("#installApp, [data-install-app], .install-app-button"));
  const hideInstallButtons = () => installButtons().forEach(button => {
    button.hidden = true;
    button.setAttribute("aria-hidden", "true");
  });
  const showInstallButtons = () => {
    if (isStandalone()) return hideInstallButtons();
    installButtons().forEach(button => { button.hidden = false; button.removeAttribute("aria-hidden"); });
  };
  if (isStandalone()) hideInstallButtons();
  let deferredInstallPrompt = null;
  window.addEventListener("beforeinstallprompt", event => {
    if (isStandalone() || installButtons().length === 0) return;
    event.preventDefault();
    deferredInstallPrompt = event;
    showInstallButtons();
  });
  installButtons().forEach(button => button.addEventListener("click", async () => {
    if (isStandalone()) return hideInstallButtons();
    if (!deferredInstallPrompt) {
      const isApple = /iphone|ipad|ipod/i.test(navigator.userAgent);
      alert(isApple ? "Safari मा Share → Add to Home Screen छान्नुहोस्।" :
        "Browser menu खोल्नुहोस् र Install app वा Add to Home screen छान्नुहोस्।");
      return;
    }
    deferredInstallPrompt.prompt();
    const choice = await deferredInstallPrompt.userChoice;
    deferredInstallPrompt = null;
    if (choice && choice.outcome === "accepted") hideInstallButtons();
  }));
  window.addEventListener("appinstalled", hideInstallButtons);

  if ("serviceWorker" in navigator && location.protocol.startsWith("http")) {
    window.addEventListener("load", async () => {
      try {
        const registration = await navigator.serviceWorker.register("./service-worker.js", {
          scope: "./", updateViaCache: "none"
        });
        await registration.update();
        document.addEventListener("visibilitychange", () => {
          if (document.visibilityState === "visible") registration.update().catch(() => {});
        });
        window.addEventListener("focus", () => registration.update().catch(() => {}));
        let hadController = Boolean(navigator.serviceWorker.controller);
        navigator.serviceWorker.addEventListener("controllerchange", () => {
          if (!hadController) { hadController = true; return; }
          if (window.__DENISKA_AUTO_UPDATE_RELOADED__) return;
          window.__DENISKA_AUTO_UPDATE_RELOADED__ = true;
          window.location.reload();
        });
      } catch (error) {
        console.warn("Deniska PWA update support could not start:", error);
      }
    });
  }
})();
