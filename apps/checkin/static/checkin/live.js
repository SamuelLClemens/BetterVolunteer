// Live board and rotating code: every few seconds read this page again and swap in the parts marked data-live; nothing else changes.
(function () {
  var parts = document.querySelectorAll("[data-live]");
  if (!parts.length || !window.fetch || !window.DOMParser) return;
  var seconds = Math.max(5, Number(parts[0].dataset.live) || 30);
  setInterval(function () {
    if (document.hidden) return;
    fetch(window.location.href, { credentials: "same-origin", headers: { "X-Requested-With": "fetch" } })
      .then(function (response) {
        return response.ok ? response.text() : "";
      })
      .then(function (html) {
        if (!html) return;
        var fresh = new DOMParser().parseFromString(html, "text/html");
        parts.forEach(function (part) {
          var update = part.id ? fresh.getElementById(part.id) : null;
          if (update) part.innerHTML = update.innerHTML;
        });
      })
      .catch(function () {});
  }, seconds * 1000);
})();
