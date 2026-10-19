// Venue pin: a "Use my location" button fills the pin field; the form works without it, and location is asked for only on the tap.
(function () {
  var tools = document.querySelector("[data-pin-tools]");
  var button = document.querySelector("[data-pin-button]");
  var field = document.getElementById("id_pin");
  var note = document.querySelector("[data-pin-note]");
  if (!tools || !button || !field || !note || !navigator.geolocation) return;
  field.closest(".field").after(tools); // sits under the pin field it fills
  tools.hidden = false;
  button.addEventListener("click", function () {
    note.textContent = button.dataset.wait;
    navigator.geolocation.getCurrentPosition(
      function (position) {
        field.value = position.coords.latitude.toFixed(6) + ", " + position.coords.longitude.toFixed(6);
        note.textContent = button.dataset.done;
      },
      function (error) {
        note.textContent = error.code === 1 ? button.dataset.denied : button.dataset.failed;
      },
      { enableHighAccuracy: true, timeout: 15000, maximumAge: 0 }
    );
  });
})();
