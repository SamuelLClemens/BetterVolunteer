// The sheet's Print button (a page may not run inline scripts, so the click is wired here).
(function () {
  var button = document.getElementById("sheet-print");
  if (button) button.addEventListener("click", function () { window.print(); });
})();
