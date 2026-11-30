// The wallet button of the donate page (BZ8b scaffold): Payment Request API, shown only when the browser can pay.
(function () {
  "use strict";
  var button = document.getElementById("wallet-pay");
  var status = document.getElementById("wallet-status");
  if (!button || !window.PaymentRequest) { return; }
  var methods;
  try { methods = JSON.parse(button.getAttribute("data-methods") || "[]"); } catch (error) { return; }
  if (!methods.length) { return; }

  function say(text) { if (status) { status.textContent = text; } }
  function csrf() {
    var field = document.querySelector("input[name=csrfmiddlewaretoken]");
    return field ? field.value : "";
  }
  function post(url, body) {
    return fetch(url, {
      method: "POST",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json", "X-CSRFToken": csrf() },
      body: JSON.stringify(body)
    }).then(function (reply) {
      return reply.json().then(function (data) { return { ok: reply.ok, data: data }; });
    });
  }

  function pay() {
    var amount = document.getElementById("donate-amount").value;
    say("");
    post(button.getAttribute("data-start"), { amount: amount }).then(function (start) {
      if (!start.ok) { say(start.data.error || button.getAttribute("data-failed")); return null; }
      var request = new PaymentRequest(start.data.methods, {
        total: {
          label: button.getAttribute("data-label"),
          amount: { currency: start.data.currency, value: start.data.value }
        }
      });
      return request.show().then(function (response) {
        return post(button.getAttribute("data-finish"), {
          reference: start.data.reference,
          details: response.details
        }).then(function (done) {
          var paid = done.ok && done.data.paid;
          return response.complete(paid ? "success" : "fail").then(function () {
            say(button.getAttribute(paid ? "data-thanks" : "data-failed"));
          });
        });
      });
    }).catch(function () { say(button.getAttribute("data-failed")); });
  }

  try {
    var probe = new PaymentRequest(methods, {
      total: { label: "-", amount: { currency: button.getAttribute("data-currency"), value: "1.00" } }
    });
    if (!probe.canMakePayment) { return; }
    probe.canMakePayment().then(function (can) {
      if (can) { button.hidden = false; button.addEventListener("click", pay); }
    }).catch(function () {});
  } catch (error) { return; }
}());
