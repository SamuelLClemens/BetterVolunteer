// Visit counter guard: asks GoatCounter's count.js to count one visit, after taking out what must not leave the browser (analytics slice, apps/core/NOTES.md).
(function () {
  "use strict";
  var gc = window.goatcounter;
  // Without count.js (blocked, or an upgrade that renamed these) nothing is counted: it never falls back to sending more.
  if (!gc || typeof gc.count !== "function" || typeof gc.get_data !== "function") return;

  // Another website's address says where a visit came from. Our own pages never do: their addresses can carry a secret.
  // The query string and fragment of an outside address are dropped too.
  function outside(referrer) {
    var url;
    try {
      url = new URL(referrer);
    } catch (e) {
      return "";
    }
    if (url.protocol !== "https:" && url.protocol !== "http:") return "";
    if (url.hostname.replace(/^www\./, "") === location.hostname.replace(/^www\./, "")) return "";
    return url.origin + url.pathname;
  }

  var original = gc.get_data;
  gc.get_data = function (vars) {
    var data = original(vars);
    data.p = String(data.p || "/").split(/[?#]/)[0] || "/"; // the path only, whatever was set
    data.q = ""; // count.js adds location.search on its own, even when the path was set
    data.r = outside(data.r || "");
    return data;
  };

  // Count once the page is visible, as count.js does on load (a tab opened in the background counts when it is first shown).
  function count() {
    if (!("visibilityState" in document) || document.visibilityState === "visible") {
      gc.count();
      return;
    }
    var later = function () {
      if (document.visibilityState !== "visible") return;
      document.removeEventListener("visibilitychange", later);
      gc.count();
    };
    document.addEventListener("visibilitychange", later);
  }
  count();
})();
