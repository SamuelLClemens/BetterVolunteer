// Check in and out: the browser reads the position on the tap and sends it with the form, and while a checked-in day's page is open and on screen it reads again every few minutes; nothing is kept in this page.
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
// While checked in, with this page open and on screen: one reading every few minutes, sent for one comparison with the venue and dropped.
// Nothing runs while the page is hidden, nothing is written to the browser, and the position is not kept after it is sent.
(function () {
  var form = document.querySelector("form[data-watch]");
  if (!form || !navigator.geolocation || !window.fetch) return;
  var every = (Number(form.dataset.every) || 10) * 60000;
  var note = form.querySelector("[data-watching]");
  var last = form.querySelector("[data-last]");
  var when = form.querySelector("[data-when]");
  var timer = 0;
  var dueAt = Date.now() + (Number(form.dataset.first) || 0) * 1000; // memory only: gone when the page closes
  function send(position) {
    var body = new FormData();
    body.append("csrfmiddlewaretoken", form.elements.csrfmiddlewaretoken.value);
    if (position) {
      body.append("lat", position.coords.latitude);
      body.append("lng", position.coords.longitude);
      body.append("accuracy", Math.round(position.coords.accuracy));
    }
    fetch(form.dataset.watch, { method: "POST", body: body, credentials: "same-origin" }).then(function (response) {
      if (response.ok && last) {
        when.textContent = new Date().toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
        last.hidden = false;
      }
    }).catch(function () {});
  }
  function arm() {
    clearTimeout(timer);
    timer = document.hidden ? 0 : setTimeout(read, Math.max(0, dueAt - Date.now()));
  }
  function read() {
    if (document.hidden) return;
    dueAt = Date.now() + every;
    arm();
    navigator.geolocation.getCurrentPosition(send, function () { send(null); }, { enableHighAccuracy: true, timeout: 15000, maximumAge: 0 });
  }
  document.addEventListener("visibilitychange", arm); // hidden: no timer at all; visible again: read now if one is due
  if (note) note.hidden = false;
  arm();
})();
