// Use my location: one tap, only then the browser asks. The position is rounded to city level, kept in this page only, used to reorder the cards already on it, and never sent, stored or logged.
(function () {
  var note = document.querySelector("[data-near-note]");
  var button = document.querySelector("[data-near-button]");
  var list = document.querySelector("[data-near-list]");
  if (!note || !button || !list || !navigator.geolocation) return;
  var cards = Array.prototype.slice.call(list.querySelectorAll("[data-near-card]"));
  var count = document.querySelector("[data-near-count]");
  var capped = document.querySelector("[data-near-capped]");
  var lang = document.documentElement.lang || undefined;
  var miles = note.dataset.unit === "mi";
  var radius = parseFloat(note.dataset.radius);
  var keep = 30;

  function km(a, b) {
    var rad = Math.PI / 180;
    var h = Math.pow(Math.sin(((b.lat - a.lat) * rad) / 2), 2) +
      Math.cos(a.lat * rad) * Math.cos(b.lat * rad) * Math.pow(Math.sin(((b.lng - a.lng) * rad) / 2), 2);
    return 2 * 6371 * Math.asin(Math.sqrt(h));
  }

  function format(distance) {
    var value = miles ? distance / 1.609344 : distance;
    try {
      return new Intl.NumberFormat(lang, { style: "unit", unit: miles ? "mile" : "kilometer", maximumFractionDigits: value < 10 ? 1 : 0 }).format(value);
    } catch (error) {
      return value.toFixed(1) + (miles ? " mi" : " km");
    }
  }

  function say(pattern, distance) {
    return pattern.replace("{distance}", distance);
  }

  function found(position) {
    // City level: two decimals is about a kilometre. Nothing below leaves this function's page.
    var origin = { lat: Math.round(position.coords.latitude * 100) / 100, lng: Math.round(position.coords.longitude * 100) / 100 };
    var placed = cards.filter(function (card) {
      return card.dataset.lat !== undefined;
    });
    placed.forEach(function (card) {
      card.distance = km(origin, { lat: parseFloat(card.dataset.lat), lng: parseFloat(card.dataset.lng) });
    });
    placed.sort(function (a, b) {
      return a.distance - b.distance;
    });
    var shown = 0;
    cards.forEach(function (card) {
      card.hidden = true;
    });
    placed.forEach(function (card) {
      list.appendChild(card);
      var inside = card.distance <= radius && shown < keep;
      card.hidden = !inside;
      var away = card.querySelector("[data-near-away]");
      if (inside) {
        shown += 1;
        away.textContent = (card.querySelector(".near-meta").textContent.trim() ? " · " : "") + say(note.dataset.away, format(card.distance));
        away.hidden = false;
      }
    });
    if (count) count.hidden = false;
    note.textContent = shown ? note.dataset.found : say(note.dataset.none, format(radius));
    button.disabled = false;
  }

  function failed(error) {
    button.disabled = false;
    note.textContent = error.code === 1 ? note.dataset.denied : note.dataset.failed;
  }

  button.hidden = false;
  button.addEventListener("click", function () {
    button.disabled = true;
    note.textContent = note.dataset.locating;
    navigator.geolocation.getCurrentPosition(found, failed, { timeout: 15000, maximumAge: 300000 });
  });
})();
