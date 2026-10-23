// Check in and out: the browser reads the position once, on the tap, and sends it with the form; nothing is kept in this page.
(function () {
  if (!navigator.geolocation) return; // without it the form still posts, with no position, and the team reviews the check-in
  document.addEventListener("submit", function (event) {
    var form = event.target;
    if (!form.matches || !form.matches("form[data-checkin]") || form.dataset.sent === "1") return;
    event.preventDefault();
    var button = form.querySelector("button[type=submit]");
    var status = form.querySelector("[data-status]");
    button.disabled = true;
    status.textContent = form.dataset.wait;
    navigator.geolocation.getCurrentPosition(
      function (position) {
        form.elements.lat.value = position.coords.latitude;
        form.elements.lng.value = position.coords.longitude;
        form.elements.accuracy.value = Math.round(position.coords.accuracy);
        form.dataset.sent = "1";
        form.submit(); // submit() does not fire this handler again
      },
      function () {
        form.dataset.sent = "1"; // the next tap goes without a position
        button.disabled = false;
        button.textContent = form.dataset.retry;
        status.textContent = form.dataset.failed;
      },
      { enableHighAccuracy: true, timeout: 15000, maximumAge: 0 }
    );
  });
})();
