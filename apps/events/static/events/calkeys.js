/* Calendar keys (CG1): m, w, d and a pick the view, t is today, k and j go to the previous and next range, as in Google Calendar. Every key is a link on the page (data-key), so with no script the links still work. */
(function () {
  "use strict";
  document.addEventListener("keydown", function (event) {
    if (event.defaultPrevented || event.ctrlKey || event.metaKey || event.altKey) {
      return;
    }
    var target = event.target;
    var tag = target && target.tagName ? target.tagName.toLowerCase() : "";
    if (tag === "input" || tag === "select" || tag === "textarea" || (target && target.isContentEditable)) {
      return;
    }
    var key = String(event.key || "").toLowerCase();
    if (key.length !== 1) {
      return;
    }
    var link = document.querySelector('a[data-key="' + key + '"]');
    if (link) {
      event.preventDefault();
      link.click();
    }
  });
})();
