// Opportunities map: one pin per venue for the days in the list (read from the cards, so map and list cannot disagree); the list works without it.
(function () {
  var box = document.querySelector("[data-map]");
  var cards = Array.prototype.slice.call(document.querySelectorAll("[data-day]"));
  var lib = window.maplibregl;
  if (!box || !cards.length || !lib) return;
  var lang = document.documentElement.lang || undefined;
  var venues = {};
  var current = null; // the open popup
  var origin = null; // where the person is, once "Closest to me" found out (kept in this page only)
  var here = null;
  var map = null;
  var ready = false;

  function visible(card) {
    return !card.hidden;
  }

  cards.forEach(function (card) {
    var lat = parseFloat(card.dataset.lat);
    var lng = parseFloat(card.dataset.lng);
    if (isNaN(lat) || isNaN(lng)) return;
    var key = lat.toFixed(5) + "," + lng.toFixed(5);
    var venue = venues[key] || (venues[key] = { lat: lat, lng: lng, cards: [] });
    venue.cards.push(card);
    card.venue = venue;
  });

  function line(card, name) {
    var source = card.querySelector("." + name);
    var copy = document.createElement("p");
    Array.prototype.forEach.call(source.childNodes, function (node) {
      copy.appendChild(node.cloneNode(true));
    });
    return copy;
  }

  function popupFor(venue) {
    var list = document.createElement("ul");
    venue.cards.filter(visible).forEach(function (card) {
      var item = document.createElement("li");
      item.appendChild(card.querySelector("h3 a").cloneNode(true));
      item.appendChild(line(card, "day-org"));
      item.appendChild(line(card, "day-when"));
      list.appendChild(item);
    });
    return new lib.Popup({ offset: 20, maxWidth: "16rem", closeOnClick: false }).setDOMContent(list);
  }

  function mark(venue) {
    Object.keys(venues).forEach(function (key) {
      var on = venues[key] === venue;
      venues[key].element.classList.toggle("is-active", on);
      venues[key].cards.forEach(function (card) {
        card.classList.toggle("is-active", on);
      });
    });
  }

  function open(venue, fromPin) {
    var popup = popupFor(venue).setLngLat([venue.lng, venue.lat]);
    popup.on("close", function () {
      if (current === popup) {
        current = null;
        mark(null);
      }
    });
    if (current) current.remove();
    current = popup.addTo(map);
    mark(venue);
    if (fromPin) {
      venue.cards.filter(visible)[0].scrollIntoView({ block: "nearest" });
    } else {
      map.easeTo({ center: [venue.lng, venue.lat], zoom: Math.max(map.getZoom(), 14) });
      box.scrollIntoView({ block: "nearest" });
    }
  }

  function pinFor(venue) {
    var button = document.createElement("button");
    var dot = document.createElement("span");
    button.type = "button";
    button.className = "pin";
    button.tabIndex = -1; // the list is the keyboard route; every pin has a "Show on map" button there
    dot.className = "pin-dot";
    button.appendChild(dot);
    button.addEventListener("click", function () {
      open(venue, true);
    });
    venue.element = button;
    venue.dot = dot;
    venue.marker = new lib.Marker({ element: button }).setLngLat([venue.lng, venue.lat]).addTo(map);
  }

  function extent() {
    var bounds = new lib.LngLatBounds();
    var count = 0;
    Object.keys(venues).forEach(function (key) {
      if (venues[key].cards.some(visible)) {
        bounds.extend([venues[key].lng, venues[key].lat]);
        count += 1;
      }
    });
    if (origin) bounds.extend([origin.lng, origin.lat]);
    return { bounds: bounds, count: count + (origin ? 1 : 0) };
  }

  function camera(view) {
    var corner = view.bounds.getNorthEast();
    var other = view.bounds.getSouthWest();
    if (corner.lng === other.lng && corner.lat === other.lat) {
      return { center: view.bounds.getCenter(), zoom: 14 };
    }
    return { bounds: view.bounds, fitBoundsOptions: { padding: 56, maxZoom: 15 } };
  }

  function refresh() {
    Object.keys(venues).forEach(function (key) {
      var venue = venues[key];
      var shown = venue.cards.filter(visible);
      venue.element.hidden = shown.length === 0;
      venue.element.setAttribute("aria-label", shown.map(function (card) {
        return card.querySelector("h3").textContent.trim();
      }).join(", "));
      venue.dot.textContent = shown.length > 1 ? new Intl.NumberFormat(lang).format(shown.length) : "";
    });
    var view = extent();
    if (!view.count) return;
    var next = camera(view);
    if (next.center) {
      map.easeTo(next);
    } else {
      map.fitBounds(next.bounds, next.fitBoundsOptions);
    }
  }

  function showYou() {
    if (!origin || !ready) return;
    if (!here) {
      var dot = document.createElement("div");
      dot.className = "you";
      here = new lib.Marker({ element: dot }).setLngLat([origin.lng, origin.lat]).addTo(map);
    }
    here.setLngLat([origin.lng, origin.lat]);
  }

  document.addEventListener("nearby:change", function (event) {
    origin = event.detail.origin;
    if (!ready) return;
    if (current) current.remove();
    showYou();
    refresh();
  });

  if (!Object.keys(venues).length) return;
  // On a phone the list shows first and the map box is not laid out (display: none): build the map the first time it is shown, at its real size.
  function build() {
    lib.setWorkerUrl(box.dataset.worker);
    box.hidden = false; // shown while it loads, so the map is made at its real size and the page does not jump
    try {
      map = new lib.Map(Object.assign({
        container: box,
        style: box.dataset.style,
        attributionControl: { compact: true },
        cooperativeGestures: true,
        locale: {
          "CooperativeGesturesHandler.MobileHelpText": box.dataset.helpTouch,
          "CooperativeGesturesHandler.WindowsHelpText": box.dataset.helpCtrl,
          "CooperativeGesturesHandler.MacHelpText": box.dataset.helpCmd
        }
      }, camera(extent()))); // starts on the pins, so the first tiles fetched are the ones in view
    } catch (error) {
      box.hidden = true; // no WebGL: the list is all there is
      return;
    }
    map.on("error", function (event) {
      if (!ready && !event.sourceId) box.hidden = true; // the style would not load (offline, blocked): hide the empty box
    });
    map.on("click", function (event) {
      // a click on the map closes the popup, but not the click on a pin that just opened it
      if (current && !event.originalEvent.target.closest(".pin")) current.remove();
    });
    map.addControl(new lib.NavigationControl({ showCompass: false }), "top-right");
    map.once("idle", function () {
      box.dataset.ready = "1"; // the first view is drawn (screenshots and tests wait for this)
    });
    map.once("load", function () {
      box.hidden = false;
      map.resize();
      Object.keys(venues).forEach(function (key) {
        pinFor(venues[key]);
      });
      ready = true;
      refresh();
      showYou();
      Array.prototype.forEach.call(document.querySelectorAll("[data-show-on-map]"), function (button) {
        var card = button.closest("[data-day]");
        button.parentNode.hidden = false;
        button.addEventListener("click", function () {
          if (card.venue) open(card.venue, false);
        });
      });
    });
  }

  function shown() {
    return box.offsetWidth > 0;
  }

  if (shown()) {
    build();
  } else {
    document.addEventListener("nearby:view", function wait() {
      if (!shown()) return;
      document.removeEventListener("nearby:view", wait);
      build();
    });
  }
})();
