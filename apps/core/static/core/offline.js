// Offline page (slice F1): shows the signed-in member's next volunteer day from their own device when there is one that has not ended; a visitor, or a member with nothing kept, sees only the offline message.
(function () {
  "use strict";
  var KEY = location.origin + "/app/card.json"; // where core/app.js keeps the card
  var again = document.getElementById("again");
  if (again) {
    again.addEventListener("click", function () {
      window.location.reload();
    });
  }

  function fill(card) {
    var box = document.getElementById("card");
    if (!box || !card || !card.title || Date.parse(card.ends_at) <= Date.now()) return;
    function text(id, value) {
      var node = document.getElementById(id);
      if (!node) return;
      node.textContent = value || "";
      node.hidden = !value;
    }
    text("card-title", card.title);
    text("card-org", card.org);
    text("card-when", card.when);
    text("card-address", card.remote ? "" : card.address);
    var link = document.getElementById("card-link");
    if (link && card.url && card.url.charAt(0) === "/") link.setAttribute("href", card.url);
    box.hidden = false;
  }

  if (!window.caches) return;
  caches
    .keys()
    .then(function (names) {
      var mine = names.filter(function (name) {
        return name.indexOf("bv-member-") === 0;
      });
      return mine.length ? caches.open(mine[0]).then(function (cache) {
        return cache.match(KEY);
      }) : null;
    })
    .then(function (hit) {
      return hit ? hit.json() : null;
    })
    .then(fill)
    .catch(function () {});
})();
