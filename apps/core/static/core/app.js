// Installable app (slice F1): registers the service worker, checks for a new release when someone returns to the app and offers it as a button (the page never reloads by itself, so nothing typed is lost), and keeps the signed-in member's next volunteer day on their own device for the offline page.
(function () {
  "use strict";
  var body = document.body;
  var release = body.getAttribute("data-release") || "";
  var member = body.getAttribute("data-card-member") || "";
  var cardUrl = body.getAttribute("data-card-url") || "";
  var banner = document.getElementById("update-banner");
  var registration = null;
  var waiting = null;
  var tapped = false;
  var dirty = false;
  var MEMBER_PREFIX = "bv-member-";
  var CARD_KEY = "/app/card.json"; // where the card sits in the member's cache; core/offline.js reads the same address
  var FRESH_MS = 5 * 60 * 1000; // a card younger than this is not fetched again

  function quiet() {}

  // Anything typed and not yet sent, in a form or in a field that stands alone: the update button asks before it reloads over it.
  document.addEventListener(
    "input",
    function (event) {
      if (event.target) dirty = true;
    },
    true
  );
  document.addEventListener(
    "submit",
    function (event) {
      dirty = false;
      var form = event.target;
      // Signing out removes the card from this device at once.
      if (form && /\/logout\/?$/.test(form.getAttribute("action") || "")) forgetMembers("");
    },
    true
  );

  function showUpdate(worker) {
    if (worker) waiting = worker;
    if (banner) banner.hidden = false;
  }

  if (banner) {
    var button = banner.querySelector("button");
    if (button) {
      button.addEventListener("click", function () {
        if (dirty && !window.confirm(banner.getAttribute("data-confirm") || "")) return;
        if (waiting) {
          tapped = true;
          waiting.postMessage({ type: "skip-waiting" });
        } else {
          window.location.reload();
        }
      });
    }
  }

  function check() {
    if (registration) registration.update().catch(quiet);
    if (!release || !window.fetch) return;
    fetch("/version.json", { cache: "no-store", credentials: "omit" })
      .then(function (response) {
        return response.json();
      })
      .then(function (data) {
        if (data && data.release && data.release !== release) showUpdate(null);
      })
      .catch(quiet);
  }

  if ("serviceWorker" in navigator) {
    // Only a tap (above) lets a waiting worker take over, and only then does the page reload: the first install, which also takes control, never does.
    navigator.serviceWorker.addEventListener("controllerchange", function () {
      if (tapped) window.location.reload();
    });
    window.addEventListener("load", function () {
      navigator.serviceWorker
        .register("/sw.js", { scope: "/" })
        .then(function (reg) {
          registration = reg;
          if (reg.waiting && navigator.serviceWorker.controller) showUpdate(reg.waiting);
          reg.addEventListener("updatefound", function () {
            var worker = reg.installing;
            if (!worker) return;
            worker.addEventListener("statechange", function () {
              if (worker.state === "installed" && navigator.serviceWorker.controller) showUpdate(worker);
            });
          });
          check();
        })
        .catch(quiet);
    });
  }

  // Coming back to the app (a tab shown again, a page restored from the back button, the network returning) asks for a new release.
  document.addEventListener("visibilitychange", function () {
    if (document.visibilityState === "visible") check();
  });
  window.addEventListener("pageshow", function (event) {
    if (event.persisted) check();
  });
  window.addEventListener("online", check);

  // The member's card: this device keeps one, for the person signed in now. Any other member's, or one kept while the switch was on, is deleted.
  function forgetMembers(keep) {
    if (!window.caches) return Promise.resolve();
    return caches.keys().then(function (names) {
      return Promise.all(
        names
          .filter(function (name) {
            return name.indexOf(MEMBER_PREFIX) === 0 && name !== keep;
          })
          .map(function (name) {
            return caches.delete(name);
          })
      );
    });
  }

  function keepCard() {
    var mine = member ? MEMBER_PREFIX + member : "";
    var key = location.origin + CARD_KEY;
    forgetMembers(mine)
      .then(function () {
        if (!mine || !cardUrl) return null;
        return caches.open(mine).then(function (cache) {
          return cache.match(key).then(function (hit) {
            var saved = hit ? Number(hit.headers.get("x-saved")) : 0;
            if (saved && Date.now() - saved < FRESH_MS) return null;
            return fetch(cardUrl, { credentials: "same-origin", cache: "no-store" }).then(function (response) {
              if (!response.ok) return caches.delete(mine);
              return response.json().then(function (data) {
                var headers = { "Content-Type": "application/json", "x-saved": String(Date.now()) };
                return cache.put(key, new Response(JSON.stringify(data.card), { headers: headers }));
              });
            });
          });
        });
      })
      .catch(quiet);
  }

  keepCard();
})();
