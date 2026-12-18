// The posting form in steps: progress bar, Back and Next, a count on every folded list. All steps stay in one form, so nothing typed is ever lost; without this script every step shows.
(function () {
  var form = document.querySelector("form[data-steps]");
  var steps = form ? Array.prototype.slice.call(form.querySelectorAll("[data-step]")) : [];
  var folds = Array.prototype.slice.call(document.querySelectorAll("[data-fold]"));
  folds.forEach(function (fold) {
    var count = fold.querySelector("[data-count]");
    if (!count) return;
    function update() {
      var n = fold.querySelectorAll("input[type=checkbox]:checked").length;
      count.textContent = n ? count.dataset.fmt.replace("@n@", n) : count.dataset.none;
    }
    fold.addEventListener("change", update);
  });
  if (!form || steps.length < 2) return;

  var bar = form.querySelector("[data-progress]");
  var dots = Array.prototype.slice.call(bar.querySelectorAll("[data-goto]"));
  var line = bar.querySelector("[data-count-line]");
  var back = form.querySelector("[data-back]");
  var next = form.querySelector("[data-next]");
  var submit = form.querySelector("[data-submit]");
  var current = 0;
  var seen = {};

  form.noValidate = true; // the browser would block a send over an empty field in a hidden step; we check each step ourselves
  bar.hidden = false;
  back.hidden = false;
  next.hidden = false;

  function show(index, focusHeading) {
    current = index;
    seen[index] = true;
    steps.forEach(function (step, i) { step.hidden = i !== index; });
    dots.forEach(function (dot, i) {
      if (i === index) dot.setAttribute("aria-current", "step");
      else dot.removeAttribute("aria-current");
      dot.classList.toggle("done", i < index || (seen[i] && i !== index));
    });
    var title = steps[index].querySelector("h2").textContent;
    line.textContent = form.dataset.fmt.replace("@n@", index + 1).replace("@total@", steps.length) + ": " + title;
    back.hidden = index === 0;
    next.hidden = index === steps.length - 1;
    submit.hidden = index !== steps.length - 1;
    if (focusHeading) {
      var heading = steps[index].querySelector("h2");
      heading.scrollIntoView({ block: "start" });
      heading.focus({ preventScroll: true });
    }
  }

  function firstInvalid(step) {
    var controls = step.querySelectorAll("input, select, textarea");
    for (var i = 0; i < controls.length; i++) {
      if (!controls[i].checkValidity()) return controls[i];
    }
    return null;
  }

  function leave(index) { // true when the step may be left forward
    var bad = firstInvalid(steps[index]);
    if (!bad) return true;
    var fold = bad.closest("details");
    while (fold) { fold.open = true; fold = fold.parentElement && fold.parentElement.closest("details"); }
    bad.reportValidity();
    bad.focus();
    return false;
  }

  function go(index) {
    if (index > current && !leave(current)) return;
    show(index, true);
  }

  back.addEventListener("click", function () { go(current - 1); });
  next.addEventListener("click", function () { go(current + 1); });
  dots.forEach(function (dot, i) { dot.addEventListener("click", function () { go(i); }); });

  form.addEventListener("keydown", function (event) { // Enter in a field moves on; it never posts half a form
    var el = event.target;
    if (event.key !== "Enter" || el.tagName === "TEXTAREA" || el.tagName === "BUTTON" || el.tagName === "SUMMARY") return;
    if (current < steps.length - 1) { event.preventDefault(); go(current + 1); }
  });

  form.addEventListener("submit", function (event) { // check every step before the post; go to the first one that is not complete
    for (var i = 0; i < steps.length; i++) {
      if (firstInvalid(steps[i])) {
        event.preventDefault();
        show(i, false);
        leave(i);
        return;
      }
    }
  });

  function reveal(target) { // open the step and folds that hold a field, then focus it
    var holder = target.closest("[data-step]");
    var index = steps.indexOf(holder);
    if (index > -1 && index !== current) show(index, false);
    var fold = target.closest("details");
    while (fold) { fold.open = true; fold = fold.parentElement && fold.parentElement.closest("details"); }
    if (!target.matches("input, select, textarea, button, a, summary")) target.setAttribute("tabindex", "-1");
    target.scrollIntoView({ block: "center" });
    target.focus({ preventScroll: true });
  }

  Array.prototype.forEach.call(form.querySelectorAll("[data-problem]"), function (link) {
    link.addEventListener("click", function (event) {
      var target = document.getElementById(link.getAttribute("href").slice(1));
      if (!target) return;
      event.preventDefault();
      reveal(target);
    });
  });

  var failed = steps.findIndex(function (step) { return step.querySelector(".has-error"); });
  var summary = document.getElementById("problems");
  dots.forEach(function (dot) { if (dot.classList.contains("failed")) seen[dots.indexOf(dot)] = true; });
  show(failed > -1 ? failed : 0, false);
  if (summary) summary.focus(); // a refused post lands on the list of what to fix, at the first step with a problem
})();
