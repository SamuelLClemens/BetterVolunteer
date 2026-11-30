// Wires the Print button of the printable card to the browser's print dialog (no inline script: strict CSP).
document.querySelectorAll("[data-print]").forEach(function (button) {
  button.addEventListener("click", function () {
    window.print();
  });
});
