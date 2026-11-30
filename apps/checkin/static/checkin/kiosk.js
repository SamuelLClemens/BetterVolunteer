// The table screen's camera: where the browser can read QR codes, a button scans a printed card and fills the card field; without it the typed field does the same work.
(function () {
  var button = document.getElementById("kiosk-scan");
  var video = document.getElementById("kiosk-video");
  var field = document.getElementById("card");
  if (!button || !video || !field || !("BarcodeDetector" in window) || !navigator.mediaDevices) return;
  button.hidden = false;
  var stream = null;
  function stop() {
    if (stream) stream.getTracks().forEach(function (track) { track.stop(); });
    stream = null;
    video.hidden = true;
  }
  button.addEventListener("click", function () {
    var detector = new BarcodeDetector({ formats: ["qr_code"] });
    navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment" } }).then(function (media) {
      stream = media;
      video.srcObject = media;
      video.hidden = false;
      video.play();
      (function look() {
        if (!stream) return;
        detector.detect(video).then(function (found) {
          if (found.length) {
            field.value = found[0].rawValue;
            stop();
            field.focus();
          } else {
            setTimeout(look, 300);
          }
        }).catch(function () { setTimeout(look, 500); });
      })();
    }).catch(function () { stop(); });
  });
  window.addEventListener("pagehide", stop);
})();
