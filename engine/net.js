// One adapter per ad network. The game only knows PLNet.start / onView / store.
(function () {
  "use strict";
  const id = window.PL_NETWORK || "web", url = window.PL_STORE_URL;
  const view = [];
  const emit = (v) => view.forEach((f) => f(v));
  document.addEventListener("visibilitychange", () => emit(!document.hidden));
  const mraidStart = (go) => {
    const m = window.mraid;
    if (!m) return; // Never start outside the container: the network would count a broken impression.
    let begun = false;
    const begin = () => { if (!begun) { begun = true; go(); } };
    const ready = () => {
      m.addEventListener("viewableChange", (v) => { if (v) begin(); emit(!!v); });
      if (m.isViewable()) begin();
    };
    m.getState() === "loading" ? m.addEventListener("ready", ready) : ready();
  };
  const now = (go) => go();
  const table = {
    web: { start: now, store: () => window.dispatchEvent(new CustomEvent("pl-store", { detail: url })) },
    applovin: { start: mraidStart, store: () => window.mraid.open(url) },
    unity: { start: mraidStart, store: () => window.mraid.open(url) },
    meta: { start: now, store: () => window.FbPlayableAd.onCTAClick() },
    google: { start: now, store: () => window.ExitApi.exit() },
  };
  window.PLNet = { id, onView: (f) => view.push(f), ...table[id] };
})();
