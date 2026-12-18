// List/Map switch on the opportunities page: below the split view one pane shows at a time (the list first); the map is built the first time it is shown.
(function () {
  var toggle = document.querySelector("[data-view-toggle]");
  var layout = document.querySelector("[data-view-layout]");
  if (!toggle || !layout) return;
  var buttons = Array.prototype.slice.call(toggle.querySelectorAll("[data-view]"));
  toggle.hidden = false;
  buttons.forEach(function (button) {
    button.addEventListener("click", function () {
      layout.dataset.view = button.dataset.view;
      buttons.forEach(function (other) {
        other.setAttribute("aria-pressed", other === button ? "true" : "false");
      });
      document.dispatchEvent(new CustomEvent("nearby:view"));
      window.dispatchEvent(new Event("resize")); // a map that was hidden measures itself again
    });
  });
})();
