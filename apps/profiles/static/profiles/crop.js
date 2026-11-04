// Crop control for the photo and banner pages (E1b): shows the chosen file in a frame of the right shape, lets the member drag it, zoom or use the arrow keys, and writes the area into four hidden fields as fractions of the picture. The form works without this file (the server then cuts the middle) and the server checks every number again.
(function () {
  "use strict";
  var form = document.querySelector("[data-crop]");
  if (!form || !window.URL || !URL.createObjectURL) return;
  var input = form.querySelector("input[type=file]");
  var stage = form.querySelector("[data-crop-stage]");
  var frame = form.querySelector("[data-crop-frame]");
  var image = form.querySelector("[data-crop-image]");
  var zoom = form.querySelector("[data-crop-zoom]");
  var note = form.querySelector("[data-crop-note]");
  var fields = {};
  form.querySelectorAll("[data-crop-field]").forEach(function (field) {
    fields[field.dataset.cropField] = field;
  });
  var ratio = Number(form.dataset.ratioW) / Number(form.dataset.ratioH);
  var maxBytes = Number(form.dataset.maxBytes);
  var url = null;
  var area = null; // the shown part, as fractions of the picture: left, top, width, height
  var base = null; // the largest part of the right shape: width and height as fractions
  var drag = null;

  form.classList.add("has-js");

  function clamp(value, low, high) {
    return Math.min(Math.max(value, low), high);
  }

  function clear() {
    if (url) URL.revokeObjectURL(url);
    url = null;
    area = null;
    stage.hidden = true;
    image.removeAttribute("src");
    Object.keys(fields).forEach(function (name) {
      fields[name].value = "";
    });
  }

  function draw() {
    image.style.width = 100 / area.w + "%";
    image.style.left = (-100 * area.x) / area.w + "%";
    image.style.top = (-100 * area.y) / area.h + "%";
    fields.x.value = area.x.toFixed(5);
    fields.y.value = area.y.toFixed(5);
    fields.w.value = area.w.toFixed(5);
    fields.h.value = area.h.toFixed(5);
  }

  function place(x, y) {
    area.x = clamp(x, 0, 1 - area.w);
    area.y = clamp(y, 0, 1 - area.h);
    draw();
  }

  function setZoom(level) {
    var centreX = area.x + area.w / 2;
    var centreY = area.y + area.h / 2;
    area.w = base.w / level;
    area.h = base.h / level;
    place(centreX - area.w / 2, centreY - area.h / 2);
  }

  image.addEventListener("load", function () {
    var width = image.naturalWidth;
    var height = image.naturalHeight;
    if (!width || !height) return image.dispatchEvent(new Event("error"));
    base = width / height >= ratio ? { w: (ratio * height) / width, h: 1 } : { w: 1, h: width / (ratio * height) };
    area = { x: 0, y: 0, w: base.w, h: base.h };
    zoom.value = "1";
    place((1 - area.w) / 2, (1 - area.h) / 2);
    stage.hidden = false;
  });

  image.addEventListener("error", function () {
    clear();
    note.textContent = form.dataset.noPreview; // the server still takes the file and cuts the middle
  });

  input.addEventListener("change", function () {
    clear();
    note.textContent = "";
    var file = input.files && input.files[0];
    if (!file) return;
    if (file.size > maxBytes) {
      input.value = "";
      note.textContent = form.dataset.tooBig;
      return;
    }
    url = URL.createObjectURL(file);
    image.src = url;
  });

  zoom.addEventListener("input", function () {
    if (area) setZoom(Number(zoom.value));
  });

  frame.addEventListener("pointerdown", function (event) {
    if (!area) return;
    frame.setPointerCapture(event.pointerId);
    drag = { x: event.clientX, y: event.clientY, left: area.x, top: area.y };
  });

  frame.addEventListener("pointermove", function (event) {
    if (!drag || !area) return;
    var box = frame.getBoundingClientRect();
    place(
      drag.left - ((event.clientX - drag.x) / box.width) * area.w,
      drag.top - ((event.clientY - drag.y) / box.height) * area.h
    );
  });

  function stop() {
    drag = null;
  }
  frame.addEventListener("pointerup", stop);
  frame.addEventListener("pointercancel", stop);

  frame.addEventListener("keydown", function (event) {
    var step = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[event.key];
    if (!step || !area) return;
    event.preventDefault();
    place(area.x + step[0] * area.w * 0.05, area.y + step[1] * area.h * 0.05);
  });

  form.addEventListener("submit", function () {
    if (!input.files || !input.files.length) clear();
  });
})();
