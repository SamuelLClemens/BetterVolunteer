// Find on a phone: the tab that is chosen, or reached with the keyboard, scrolls whole into view inside its one row. Moves the row only, never the page.
(function () {
  var row = document.querySelector(".find-tabs");
  if (!row) return;
  var room = 8; // the focus ring and a little air

  function show(tab) {
    if (!tab || row.scrollWidth <= row.clientWidth) return;
    var box = tab.getBoundingClientRect();
    var edge = row.getBoundingClientRect();
    if (box.left < edge.left + room) row.scrollLeft -= edge.left + room - box.left;
    else if (box.right > edge.right - room) row.scrollLeft += box.right - edge.right + room;
  }

  show(row.querySelector("[aria-current]"));
  row.addEventListener("focusin", function (event) {
    show(event.target.closest("a"));
  });
})();
