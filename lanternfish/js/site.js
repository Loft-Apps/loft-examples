// Everything the pages share: one Loft client, and the account corner of the
// header. Loft is the whole backend: sign-in, tokens, models, storage.
(function () {
  "use strict";

  var loft = Loft.init({ name: "Lanternfish", server: window.LOFT_URL });
  var $ = function (id) { return document.getElementById(id); };

  function el(tag, attrs, text) {
    var e = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (k) { e.setAttribute(k, attrs[k]); });
    if (text != null) e.textContent = text;
    return e;
  }

  // Signed out: one button. Signed in: the balance, Add tokens, Sign out.
  function drawAccount() {
    var box = $("account");
    if (!box) return;
    box.replaceChildren();
    if (!loft.signedIn) {
      var signIn = el("button", { class: "btn btn-amber btn-small", "data-sign-in": "" }, "Sign in with Loft");
      signIn.onclick = function () { loft.signIn().catch(function (e) { alert(e.message); }); };
      box.append(signIn);
      return;
    }
    var balance = el("span", { class: "balance" });
    balance.append(el("b", { id: "balance" }, "…"), " tokens");
    var add = el("button", { class: "btn btn-line btn-small" }, "Add tokens");
    add.onclick = function () { loft.buy(); };
    var out = el("button", { class: "link" }, "Sign out");
    out.onclick = function () { loft.signOut(); };
    box.append(balance, add, out);
    refreshBalance();
  }

  function refreshBalance() {
    if (!loft.signedIn) return Promise.resolve();
    return loft.wallet().then(function (w) {
      var b = $("balance");
      if (b) b.textContent = Number(w.balance_tokens || 0).toLocaleString();
    }, function () {});
  }

  loft.onChange(drawAccount);
  document.addEventListener("visibilitychange", function () {
    if (document.visibilityState === "visible") refreshBalance();
  });

  window.lanternfish = {
    loft: loft,
    el: el,
    refreshBalance: refreshBalance,
    // Every page waits for this before reading loft.signedIn.
    ready: loft.ready().then(function () { drawAccount(); return loft; },
                             function (e) { drawAccount(); throw e; }),
  };
})();
