/* The Print button of the window sticker page (slice BZ1): hidden until this script runs, then it opens the browser's print dialog. The site's policy allows no inline script, so the click is wired here. */
(function () {
  var button = document.querySelector("[data-print]");
  if (!button) {
    return;
  }
  button.hidden = false;
  button.addEventListener("click", function () {
    window.print();
  });
})();
