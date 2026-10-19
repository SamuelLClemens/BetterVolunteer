// Closest to me: one tap orders the list by distance and offers a distance filter; the position stays in this page and is never sent, stored or logged.
(function () {
  var tools = document.querySelector("[data-nearby]");
  var list = document.querySelector("[data-days]");
  if (!tools || !list || !navigator.geolocation) return;
  var button = tools.querySelector("[data-nearby-button]");
  var field = tools.querySelector("[data-radius-field]");
  var radius = tools.querySelector("[data-radius]");
  var note = tools.querySelector("[data-nearby-note]");
  var count = document.querySelector("[data-count]");
  var cards = Array.prototype.slice.call(list.querySelectorAll("[data-day]"));
  var lang = document.documentElement.lang || undefined;
  var miles = /-US$/i.test(navigator.language || "");
  var origin = null;

  // Great-circle distance in km, the same formula as apps/events/geo.py.
  function km(a, b) {
    var rad = Math.PI / 180;
    var h = Math.pow(Math.sin(((b.lat - a.lat) * rad) / 2), 2) +
      Math.cos(a.lat * rad) * Math.cos(b.lat * rad) * Math.pow(Math.sin(((b.lng - a.lng) * rad) / 2), 2);
    return 2 * 6371 * Math.asin(Math.sqrt(h));
  }

  function format(distance) {
    var value = miles ? distance * 0.621371 : distance;
    try {
      return new Intl.NumberFormat(lang, {
        style: "unit",
        unit: miles ? "mile" : "kilometer",
        maximumFractionDigits: value < 10 ? 1 : 0
      }).format(value);
    } catch (error) {
      return value.toFixed(1) + (miles ? " mi" : " km");
    }
  }

  function say(pattern, distance) {
    return pattern.replace("{distance}", distance);
  }

  (miles ? [3, 6, 15, 30] : [5, 10, 25, 50]).forEach(function (step) {
    var option = document.createElement("option");
    option.value = String(miles ? step * 1.609344 : step);
    option.textContent = format(miles ? step * 1.609344 : step);
    radius.appendChild(option);
  });

  function apply() {
    var limit = radius.value ? parseFloat(radius.value) : null;
    var shown = 0;
    cards.forEach(function (card) {
      card.hidden = limit !== null && card.distance > limit;
      if (!card.hidden) shown += 1;
    });
    if (count) count.hidden = limit !== null;
    if (limit === null) {
      note.textContent = tools.dataset.found;
    } else {
      note.textContent = say(shown ? tools.dataset.within : tools.dataset.none, format(limit));
    }
    document.dispatchEvent(new CustomEvent("nearby:change", { detail: { origin: origin } }));
  }

  function found(position) {
    origin = { lat: position.coords.latitude, lng: position.coords.longitude };
    cards.forEach(function (card) {
      card.distance = km(origin, { lat: parseFloat(card.dataset.lat), lng: parseFloat(card.dataset.lng) });
      var away = card.querySelector("[data-distance]");
      away.textContent = say(tools.dataset.away, format(card.distance));
      away.hidden = false;
    });
    cards.slice().sort(function (a, b) {
      return a.distance - b.distance;
    }).forEach(function (card) {
      list.appendChild(card);
    });
    field.hidden = false;
    button.disabled = false;
    apply();
  }

  function failed(error) {
    button.disabled = false;
    note.textContent = error.code === 1 ? tools.dataset.denied : tools.dataset.failed;
  }

  tools.hidden = false;
  radius.addEventListener("change", apply);
  button.addEventListener("click", function () {
    button.disabled = true;
    note.textContent = tools.dataset.locating;
    navigator.geolocation.getCurrentPosition(found, failed, { timeout: 15000, maximumAge: 300000 });
  });
})();
