// Loft as the whole backend of a website. Copy this file.
// Version 2026-12-02.1 (also Loft.version). Never edit it in place: to update,
// replace the whole file with the latest from loft-examples.
//
// For a site with no server of its own: plain HTML pages on any static host.
// People sign in with Loft, generate images and video with their Loft tokens,
// and what they make is kept in their Loft project. The site writes no
// accounts, billing, storage or job queue.
//
//     <script src="loft.js"></script>
//     <script>
//       const loft = Loft.init({ name: "My Site" });
//       loft.ready().then(() => { ... });
//     </script>
//
// What a site may do is decided by Loft when the person clicks Allow: see their
// projects and files, generate, add files (reference images) and start
// projects. Nothing it could change or delete. What it makes or adds goes in
// the project's Tools library, in an asset named after the site, with how it
// was made. The key is kept in this browser (localStorage) and refreshes itself.
//
// Loft.init(options)
//     name       your site's name: people see it on Loft's Allow page, and
//                its results go in an asset of that name (required)
//     server     Loft's address (default https://app.loftapps.com)
//     redirect   where Loft sends people back after Allow (default: the page
//                that called signIn). It must be https, or http on localhost.
//     clientId   your site's id from Loft's Developers app ("vendor-..."), for a
//                site that gets paid: a fee on each generation, or charging
//                for its own actions (below). Its redirect must be one of the
//                return addresses registered there. Without it, the site
//                registers itself on first sign-in and can only generate.
//
// loft.ready()                       finishes a sign-in if Loft just sent the
//                                    person back here, and checks the person is
//                                    still signed in; call it on every page
// loft.onChange(fn)                  fn() when the person signs in or out: here,
//                                    in another tab, or by signing out of Loft
// loft.signedIn                      true once signed in
// loft.signIn() / loft.signOut()     call signIn from a click. In another site's
//                                    frame (an editor's preview: Lovable, Bolt
//                                    ...) it opens Loft in a popup and resolves
//                                    once signed in (or cancelled)
// loft.organization                  {code, name}
// loft.buyTokensUrl                  Loft's page for buying more tokens (comes
//                                    back to this page): same as loft.buyUrl()
// await loft.packs()                 no sign-in needed: the token packs people
//                                    can buy, [{code, name, tokens, price:
//                                    {amount_cents, currency}}], for a pricing page
// loft.buy(pack)                     goes to Loft's page to buy that pack (a code
//                                    from packs(); none: the person picks), for
//                                    the person's organization; Loft takes the
//                                    payment and sends them back to this page.
//                                    Call it from a click: in a frame it opens a
//                                    popup, and onChange listeners hear when
//                                    it's done (show the new balance)
// loft.buyUrl(pack, returnTo)        the address loft.buy() goes to, for a link
// loft.feePercent                    your fee on each generation, as the person
//                                    allowed it (sites registered with a fee)
//
// Charging for your own actions (sites registered with a clientId). You set
// the price; Loft doesn't need to know it. Reserve before the work, charge
// what it used after (never more than reserved), release if it didn't happen.
// It all counts against the monthly limit the studio set for your site.
// loft.canCharge                     true when this sign-in can charge
// await loft.run({project, tokens, description, reference}, work)
//                                    the whole thing in one call: reserves
//                                    `tokens`, awaits work(hold), charges, or
//                                    releases if work throws. work may return
//                                    {tokens} to charge less than reserved.
//                                    Returns {hold, charged, result} (result:
//                                    what work returned). reference: your own
//                                    id for the action, so a retry can't
//                                    charge twice (default: a new one)
// await loft.tokens()                {wallet, month_limit, month_used,
//                                    month_left, projects: [{code, name}]}:
//                                    what your site may still charge
// await loft.reserve({project, tokens, description, reference})
//                                    {hold, tokens, project}
// await loft.charge(hold, tokens, description)
// await loft.release(hold, description)
// A refusal is a LoftError with .code: "insufficient_tokens", "monthly_limit",
// "run_limit", "budget", "not_enabled", "project_not_allowed", "paused",
// "too_fast"; its message is written for the person.
// await loft.me()                    {login, display_name, email}
// await loft.wallet()                {balance_tokens, spent_tokens}
// await loft.projects()              [{code, name}]
// await loft.createProject(name, {description})
//                                    starts a project: {code, name}. Refused
//                                    (LoftError, status 403) for someone not
//                                    allowed to make projects, or whose plan
//                                    has as many as it allows
// await loft.models(project, type)   [{model, name, description, params, types,
//                                    default, inputs, price}]  type: "text_to_image",
//                                    "image_to_image", "text_to_video",
//                                    "image_to_video". default: the types the
//                                    project uses it for; inputs: what it needs
//                                    ("start frame (required)"); slots: the
//                                    same for code, [{role, param, required,
//                                    max}]; price: below
// loft.imageInput(model, code, role)
//                                    the generate options that give a model
//                                    one image: {start_image_code: code},
//                                    {reference_image_codes: [code]} or
//                                    {input_item_codes: [code]}, whichever
//                                    that model needs ({} if it takes none).
//                                    loft.generate(Object.assign({project,
//                                    model: m.model, prompt}, loft.imageInput(m, code)))
//                                    role ("start_frame", "end_frame",
//                                    "reference"): put it in that slot instead,
//                                    {} if the model has none; merge one call
//                                    per image for several
// loft.hasSlot(model, role)          true if the model takes that input (to
//                                    show an "end frame" field only when it does)
// await loft.prices(type)            no sign-in needed: Loft's catalogue with
//                                    prices, for a pricing page. {models: [{model,
//                                    name, description, types, price}], rounding}
//                                    price: {per: "image"|"second"|"megapixel"|"run",
//                                    tokens (per unit), typical (tokens for one
//                                    run at default settings), by_resolution
//                                    (only where resolution sets the rate)}, or
//                                    null when it can't be priced ahead
// loft.priceText(price)              a price in words, for showing as it is:
//                                    "about 4 tokens an image", "about 4 tokens
//                                    a second (20 at the default settings)";
//                                    "" for null (show nothing)
// await loft.addFiles(project, files, {note, inputs})
//                                    uploads files (a FileList or File[], e.g.
//                                    from <input type=file>) into the project:
//                                    [{code, name, kind}]. Pass a code as
//                                    start_image_code / input_item_codes to
//                                    generate from it
// await loft.items(project, {app, mine, kind, limit, offset})
//                                    the project's files, newest first:
//                                    [{code, name, kind, status, created_on,
//                                    created_by, prompt, model}]. app (default
//                                    true): only what this site made or added;
//                                    false: everything in the project the
//                                    person can see. mine: only theirs. kind:
//                                    "image", "video" or "audio". prompt and
//                                    model are set for generations
// await loft.generate({project, model, prompt, params,
//                      start_image_code, end_image_code, input_item_codes})
//                                    starts a run: {queue_code}. The codes are
//                                    items made earlier (from wait)
// await loft.wait(queue_code)        until done: {status, items: [{code, name, kind}]}
//                                    kind: "image", "video" or "audio": which
//                                    element to show it in
// await loft.fileUrl(item_code)      a URL for <img src>, <video src> or <audio src>,
//                                    good until the page closes: to keep a
//                                    result, save its item code and call
//                                    fileUrl again on the next visit
//
// When Loft says no (out of tokens, not allowed, a bad prompt) these throw a
// LoftError whose message is written for the person: show it as it is.
// A key from before the site could add files or start projects is refused
// those with a message asking the person to sign in again.

(function () {
  "use strict";

  var DEFAULT_SERVER = "https://app.loftapps.com";

  function LoftError(message, status, code) {
    var e = new Error(message);
    e.name = "LoftError";
    e.status = status || 0;
    e.code = code || "";
    return e;
  }

  function b64url(bytes) {
    var s = "";
    bytes = new Uint8Array(bytes);
    for (var i = 0; i < bytes.length; i++) s += String.fromCharCode(bytes[i]);
    return btoa(s).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
  }

  function random(n) {
    var a = new Uint8Array(n);
    crypto.getRandomValues(a);
    return b64url(a);
  }

  // The PKCE challenge. Browsers only offer crypto.subtle on https and
  // localhost, so a page tried over http on a local network address uses the
  // small SHA-256 below instead.
  function sha256(text) {
    var bytes = new TextEncoder().encode(text);
    if (window.crypto && crypto.subtle) return crypto.subtle.digest("SHA-256", bytes).then(b64url);
    return Promise.resolve(b64url(sha256Bytes(bytes)));
  }

  function sha256Bytes(msg) {
    var K = [], H = [1779033703, 3144134277, 1013904242, 2773480762, 1359893119, 2600822924, 528734635, 1541459225];
    for (var c = 2, n = 0; n < 64; c++) {
      for (var d = 2, prime = true; d * d <= c; d++) if (c % d === 0) { prime = false; break; }
      if (prime) K[n++] = (Math.pow(c, 1 / 3) % 1) * 4294967296 | 0;
    }
    var len = msg.length, total = ((len + 9 + 63) >> 6) << 6, m = new Uint8Array(total);
    m.set(msg);
    m[len] = 0x80;
    var bits = len * 8;
    m[total - 4] = bits >>> 24; m[total - 3] = bits >>> 16; m[total - 2] = bits >>> 8; m[total - 1] = bits;
    var w = new Array(64);
    for (var off = 0; off < total; off += 64) {
      for (var i = 0; i < 16; i++) {
        w[i] = (m[off + 4 * i] << 24) | (m[off + 4 * i + 1] << 16) | (m[off + 4 * i + 2] << 8) | m[off + 4 * i + 3];
      }
      for (i = 16; i < 64; i++) {
        var a = w[i - 15], b = w[i - 2];
        var s0 = ((a >>> 7) | (a << 25)) ^ ((a >>> 18) | (a << 14)) ^ (a >>> 3);
        var s1 = ((b >>> 17) | (b << 15)) ^ ((b >>> 19) | (b << 13)) ^ (b >>> 10);
        w[i] = (w[i - 16] + s0 + w[i - 7] + s1) | 0;
      }
      var h = H.slice();
      for (i = 0; i < 64; i++) {
        var e = h[4], x = h[0];
        var t1 = (h[7] + (((e >>> 6) | (e << 26)) ^ ((e >>> 11) | (e << 21)) ^ ((e >>> 25) | (e << 7))) +
          ((e & h[5]) ^ (~e & h[6])) + K[i] + w[i]) | 0;
        var t2 = ((((x >>> 2) | (x << 30)) ^ ((x >>> 13) | (x << 19)) ^ ((x >>> 22) | (x << 10))) +
          ((x & h[1]) ^ (x & h[2]) ^ (h[1] & h[2]))) | 0;
        h = [(t1 + t2) | 0, x, h[1], h[2], (h[3] + t1) | 0, e, h[5], h[6]];
      }
      for (i = 0; i < 8; i++) H[i] = (H[i] + h[i]) | 0;
    }
    var out = new Uint8Array(32);
    for (i = 0; i < 8; i++) {
      out[4 * i] = H[i] >>> 24; out[4 * i + 1] = H[i] >>> 16; out[4 * i + 2] = H[i] >>> 8; out[4 * i + 3] = H[i];
    }
    return out;
  }

  function kindOf(name) {
    var ext = String(name || "").split(".").pop().toLowerCase();
    if (/^(mp4|mov|webm|m4v|mkv)$/.test(ext)) return "video";
    if (/^(wav|mp3|m4a|aac|ogg|flac)$/.test(ext)) return "audio";
    return "image";
  }

  function hereWithoutQuery() {
    return location.origin + location.pathname;
  }

  function Client(options) {
    if (!options || !options.name) throw LoftError("Loft.init needs your site's name");
    this.name = options.name;
    this.server = (options.server || DEFAULT_SERVER).replace(/\/+$/, "");
    this.redirect = options.redirect || null;
    this.registeredId = options.clientId || null;
    this.storeKey = "loft:" + this.server;
    this._files = {};
    this._listeners = [];
    this._load();
    // Signed in or out in another tab of this site.
    var self = this;
    window.addEventListener("storage", function (e) {
      if (e.key === self.storeKey) { self._load(); self._changed(); }
    });
  }

  Client.prototype.onChange = function (fn) {
    this._listeners.push(fn);
  };

  Client.prototype._changed = function () {
    this._listeners.forEach(function (fn) { try { fn(); } catch (e) { console.error(e); } });
  };

  Client.prototype._load = function () {
    try {
      this.session = JSON.parse(localStorage.getItem(this.storeKey)) || null;
    } catch (e) {
      this.session = null;
    }
    // Signed in under another id (before the site registered in Developers):
    // that key doesn't carry the site's fee, so sign in again.
    if (this.session && this.registeredId && this.session.client_id &&
        this.session.client_id !== this.registeredId) {
      localStorage.removeItem(this.storeKey);
      this.session = null;
    }
    this.signedIn = !!(this.session && this.session.access_token);
    this.organization = this.session ? this.session.organization : null;
    this.buyTokensUrl = this.session ? this.buyUrl() : null;
    this.feePercent = this.session ? Number(this.session.fee_percent || 0) : 0;
    this.canCharge = !!(this.session && this.session.can_charge);
  };

  Client.prototype._save = function (session) {
    var was = this.signedIn;
    if (session) localStorage.setItem(this.storeKey, JSON.stringify(session));
    else localStorage.removeItem(this.storeKey);
    this._load();
    if (was !== this.signedIn) this._changed();
  };

  // ── Sign in with Loft ─────────────────────────────────────────────────────

  // A site registers itself the first time; Loft signs the registration, so
  // the client id can be kept and reused. One per return address.
  Client.prototype._clientId = function (redirect) {
    if (this.registeredId) return Promise.resolve(this.registeredId);
    var key = "loft:client:" + this.server + ":" + redirect + ":" + this.name;
    var known = localStorage.getItem(key);
    if (known) return Promise.resolve(known);
    return fetch(this.server + "/oauth/register", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ client_name: this.name, redirect_uris: [redirect], scope: "website" }),
    }).then(function (r) {
      return r.json().then(function (body) {
        if (!r.ok) throw LoftError(body.error_description || "Loft refused this site", r.status);
        localStorage.setItem(key, body.client_id);
        return body.client_id;
      });
    });
  };

  // Inside another site's frame (an editor's preview: Lovable, Bolt,
  // CodeSandbox ...) Loft's pages can't be shown, since Loft refuses to be
  // framed so nobody can be tricked into clicking Allow. There, sign-in and
  // buying open Loft in a popup that comes back to this page and hands the
  // result to the frame. Call signIn() and buy() from a click, so the browser
  // lets the popup open.
  function framed() {
    try { return window.self !== window.top; } catch (e) { return true; }
  }

  function openPopup() {
    var w = 520, h = 720;
    var left = Math.max(0, (screen.width - w) / 2), top = Math.max(0, (screen.height - h) / 2);
    var popup = window.open("", "loft", "popup,width=" + w + ",height=" + h + ",left=" + left + ",top=" + top);
    if (!popup) {
      throw LoftError("Your browser blocked Loft's sign-in window. Allow pop-ups for this page, " +
                      "or open the page in its own tab.");
    }
    return popup;
  }

  // In the popup, back from Loft: hand the result to the page that opened it,
  // on this same site only, and close.
  function handBack(message) {
    var opener = null;
    try { opener = window.opener; } catch (e) { opener = null; }
    if (!opener || opener === window) return false;
    try {
      opener.postMessage(message, location.origin);
    } catch (e) {
      return false;
    }
    window.close();
    return true;
  }

  Client.prototype.signIn = function () {
    var self = this;
    var popup = framed() ? openPopup() : null;     // now, while it is still the click
    var redirect = this.redirect || hereWithoutQuery();
    var verifier = random(48);
    var state = (popup ? "p." : "") + random(16);  // "p.": come back in a popup
    return Promise.all([this._clientId(redirect), sha256(verifier)]).then(function (r) {
      var pending = { verifier: verifier, state: state, client_id: r[0], redirect: redirect,
                      back: location.href, popup: !!popup };
      sessionStorage.setItem("loft:pending", JSON.stringify(pending));
      var url = self.server + "/oauth/authorize?" + new URLSearchParams({
        response_type: "code", client_id: r[0], redirect_uri: redirect,
        code_challenge: r[1], code_challenge_method: "S256", state: state, scope: "website",
      });
      if (!popup) {
        location.href = url;
        return;
      }
      popup.location.href = url;
      return self._awaitPopup(popup, function (data) {
        if (data.type !== "loft:signin" || data.state !== pending.state) return null;
        sessionStorage.removeItem("loft:pending");
        if (!data.code) return Promise.resolve(self);          // cancelled on Loft's Allow page
        return self._token({
          grant_type: "authorization_code", code: data.code, client_id: pending.client_id,
          redirect_uri: pending.redirect, code_verifier: pending.verifier,
        }, pending.client_id).then(function () { return self; });
      });
    }, function (e) {
      if (popup) popup.close();
      throw e;
    });
  };

  // Wait for the popup to hand back a message `handle` accepts (it returns a
  // promise for it, or null to keep waiting); resolve when it does, or when
  // the person closes the popup.
  Client.prototype._awaitPopup = function (popup, handle) {
    var self = this;
    return new Promise(function (resolve, reject) {
      var done = false;
      function finish() {
        done = true;
        window.removeEventListener("message", onMessage);
        clearInterval(timer);
      }
      function onMessage(e) {
        if (done || e.origin !== location.origin || e.source !== popup || !e.data) return;
        var p = handle(e.data);
        if (!p) return;
        finish();
        p.then(resolve, reject);
      }
      window.addEventListener("message", onMessage);
      var timer = setInterval(function () {
        if (!done && popup.closed) {
          finish();
          resolve(self);
        }
      }, 500);
    });
  };

  Client.prototype.ready = function () {
    var params = new URLSearchParams(location.search);
    // This page is Loft's popup coming back: hand over and close.
    if (params.get("loft_popup") === "buy" && handBack({ type: "loft:bought" })) {
      return new Promise(function () {});
    }
    if (params.get("loft_popup") === "buy") {      // opened on its own: just tidy the address
      params.delete("loft_popup");
      history.replaceState(null, "", hereWithoutQuery() + (params.toString() ? "?" + params : "") + location.hash);
    }
    var pending = JSON.parse(sessionStorage.getItem("loft:pending") || "null");
    if (/^p\./.test(params.get("state") || "") && (params.get("code") || params.get("error")) &&
        handBack({ type: "loft:signin", code: params.get("code"), state: params.get("state") })) {
      return new Promise(function () {});
    }
    if (!pending || pending.popup || params.get("state") !== pending.state) return this._check();
    sessionStorage.removeItem("loft:pending");
    var self = this;
    // Back to where the person clicked Sign in: this page without Loft's
    // query, or the page they started on if that was another one.
    var clean = function () {
      var back = pending.back && pending.back.indexOf(location.origin + "/") === 0 ? pending.back : null;
      if (back && back.split(/[?#]/)[0] !== hereWithoutQuery()) location.replace(back);
      else history.replaceState(null, "", back || hereWithoutQuery());
    };
    if (!params.get("code")) {
      clean();
      return Promise.resolve(this); // cancelled on Loft's Allow page
    }
    return this._token({
      grant_type: "authorization_code", code: params.get("code"),
      client_id: pending.client_id, redirect_uri: pending.redirect,
      code_verifier: pending.verifier,
    }, pending.client_id).then(function () {
      clean();
      return self;
    });
  };

  // Still signed in? A website's sign-in lasts as long as the person's Loft
  // session: signing out of Loft ends it. A refused key clears itself (_call).
  Client.prototype._check = function () {
    var self = this;
    if (!this.signedIn) return Promise.resolve(this);
    return this._call("GET", "/context").then(function () { return self; }, function () { return self; });
  };

  Client.prototype._token = function (form, clientId) {
    var self = this;
    return fetch(this.server + "/oauth/token", {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: new URLSearchParams(form),
    }).then(function (r) {
      return r.json().then(function (body) {
        if (!r.ok) {
          self._save(null);
          throw LoftError(body.error_description || "Please sign in with Loft again", 401);
        }
        body.client_id = clientId;
        self._save(body);
        return body;
      });
    });
  };

  Client.prototype.signOut = function () {
    var s = this.session;
    this._save(null);
    if (s && s.refresh_token) {
      return fetch(this.server + "/oauth/revoke", {
        method: "POST",
        headers: { "Content-Type": "application/x-www-form-urlencoded" },
        body: new URLSearchParams({ token: s.refresh_token }),
      }).catch(function () {});
    }
    return Promise.resolve();
  };

  // ── Calls ─────────────────────────────────────────────────────────────────

  // One call to the API, with a refresh and one retry when the key has lapsed.
  Client.prototype._call = function (method, path, body, raw, retried) {
    var self = this;
    if (!this.signedIn) return Promise.reject(LoftError("Sign in with Loft first", 401));
    var headers = { Authorization: "Bearer " + this.session.access_token };
    var form = typeof FormData !== "undefined" && body instanceof FormData;
    if (body !== undefined && !form) headers["Content-Type"] = "application/json";
    return fetch(this.session.api_base + path, {
      method: method, headers: headers,
      body: body === undefined || form ? body : JSON.stringify(body),
    }).then(function (r) {
      if (r.status === 401 && !retried) {
        return self._token({
          grant_type: "refresh_token", refresh_token: self.session.refresh_token,
          client_id: self.session.client_id,
        }, self.session.client_id).then(function () {
          return self._call(method, path, body, raw, true);
        });
      }
      if (r.ok) return raw ? r.blob() : r.json();
      return r.json().catch(function () { return {}; }).then(function (e) {
        var message = e.message || e.error || "Loft is unavailable right now. Try again shortly.";
        if (r.status === 403 && /not issued with the/.test(message)) {
          message = "Sign out and sign in again to let " + self.name + " do this.";
        }
        throw LoftError(message, r.status, e.error);
      });
    }, function () {
      throw LoftError("Loft is unavailable right now. Try again shortly.");
    });
  };

  Client.prototype.me = function () {
    return this._call("GET", "/context").then(function (c) { return c.user; });
  };

  Client.prototype.wallet = function () {
    return this._call("GET", "/wallet");
  };

  Client.prototype.projects = function () {
    return this._call("GET", "/jobs").then(function (r) {
      return (r.jobs || []).map(function (j) { return { code: j.code, name: j.name || j.code }; });
    });
  };

  Client.prototype.createProject = function (name, options) {
    var body = { name: name };
    if (options && options.description) body.description = options.description;
    return this._call("POST", "/jobs", body).then(function (j) {
      return { code: j.code, name: j.name || j.code };
    });
  };

  // The slot one image goes in: the role asked for, else the first the model
  // requires, else its first.
  Client.prototype.imageInput = function (model, code, role) {
    var slots = ((model && model.slots) || []).filter(function (s) { return s.param; });
    var slot = role
      ? slots.filter(function (s) { return s.role === role; })[0]
      : slots.filter(function (s) { return s.required; })[0] || slots[0];
    var out = {};
    if (!slot) return out;
    out[slot.param] = /_codes$/.test(slot.param) ? [code] : code;
    return out;
  };

  Client.prototype.hasSlot = function (model, role) {
    return ((model && model.slots) || []).some(function (s) { return s.role === role && s.param; });
  };

  var PER = { image: "an image", second: "a second", megapixel: "a megapixel", run: "a run" };

  Client.prototype.priceText = function (price) {
    if (!price) return "";
    var n = function (x) { return Number(x).toLocaleString(); };
    var text = "about " + n(price.tokens) + " tokens " + (PER[price.per] || "a run");
    if ((price.per === "second" || price.per === "megapixel") && price.typical) {
      text += " (" + n(price.typical) + " at the default settings)";
    }
    return text;
  };

  // Needs no sign-in: what a pricing page shows before anyone has an account.
  // Buying tokens happens on Loft's page: the site never handles payment.
  // Loft sends the person back only to this site (an address it signed in from).
  Client.prototype.buyUrl = function (pack, returnTo) {
    var q = new URLSearchParams();
    if (pack) q.set("pack", pack);
    if (this.organization) q.set("org", this.organization.code);
    var id = (this.session && this.session.client_id) || this.registeredId;
    if (id) q.set("client_id", id);
    q.set("return", returnTo || location.href);
    return this.server + "/buy?" + q.toString();
  };

  // In a frame, buying happens in a popup; it resolves when the popup is done
  // (paid or closed), and onChange listeners hear about it, to show the new
  // balance.
  Client.prototype.buy = function (pack) {
    if (!framed()) {
      location.assign(this.buyUrl(pack));
      return Promise.resolve();
    }
    var self = this;
    var popup = openPopup();
    var back = new URL(location.href);
    back.searchParams.set("loft_popup", "buy");
    popup.location.href = this.buyUrl(pack, back.toString());
    return this._awaitPopup(popup, function (data) {
      return data.type === "loft:bought" ? Promise.resolve(self) : null;
    }).then(function () {
      self._changed();
      return self;
    });
  };

  Client.prototype.packs = function () {
    return fetch(this.server + "/api/v1/packs").then(function (r) {
      if (!r.ok) throw LoftError("Loft's token packs are unavailable right now. Try again shortly.", r.status);
      return r.json();
    }, function () {
      throw LoftError("Loft is unavailable right now. Try again shortly.");
    }).then(function (body) { return body.packs || []; });
  };

  Client.prototype.prices = function (type) {
    var q = type ? "?type=" + encodeURIComponent(type) : "";
    return fetch(this.server + "/api/v1/models" + q).then(function (r) {
      if (!r.ok) throw LoftError("Loft's prices are unavailable right now. Try again shortly.", r.status);
      return r.json();
    }, function () {
      throw LoftError("Loft is unavailable right now. Try again shortly.");
    });
  };

  // ── Charging for your own actions ─────────────────────────────────────────

  Client.prototype.tokens = function () {
    return this._call("GET", "/tokens");
  };

  Client.prototype.reserve = function (options) {
    var o = options || {};
    return this._call("POST", "/tokens/holds", {
      project: o.project, tokens: o.tokens, description: o.description || "",
      reference: o.reference || "act-" + Date.now().toString(36) + "-" +
        Math.random().toString(36).slice(2, 8),
    });
  };

  Client.prototype.charge = function (hold, tokens, description) {
    return this._call("POST", "/tokens/holds/" + encodeURIComponent(hold) + "/charge",
                      { tokens: tokens, description: description || "" });
  };

  Client.prototype.release = function (hold, description) {
    return this._call("POST", "/tokens/holds/" + encodeURIComponent(hold) + "/release",
                      { description: description || "" });
  };

  Client.prototype.run = function (options, work) {
    var self = this;
    var o = options || {};
    return this.reserve(o).then(function (r) {
      var hold = r.hold;
      return Promise.resolve().then(function () { return work(hold); }).then(function (result) {
        var used = result && result.tokens != null ? result.tokens : o.tokens;
        return self.charge(hold, used, o.description).then(function (c) {
          return { hold: hold, charged: c.charged, result: result };
        });
      }, function (err) {
        return self.release(hold, "Didn't happen").catch(function () {}).then(function () { throw err; });
      });
    });
  };

  Client.prototype.addFiles = function (project, files, options) {
    var o = options || {};
    var form = new FormData();
    Array.prototype.forEach.call(files || [], function (f) { form.append("files", f, f.name); });
    if (o.note) form.append("note", o.note);
    if (o.inputs && o.inputs.length) form.append("inputs", o.inputs.join(","));
    return this._call("POST", "/jobs/" + encodeURIComponent(project) + "/files", form)
      .then(function (r) { return r.items || []; });
  };

  Client.prototype.items = function (project, options) {
    var o = options || {};
    var q = new URLSearchParams();
    if (o.app !== false) q.set("app", "1");
    if (o.mine) q.set("mine", "1");
    ["kind", "limit", "offset"].forEach(function (k) { if (o[k] != null) q.set(k, o[k]); });
    return this._call("GET", "/jobs/" + encodeURIComponent(project) + "/items?" + q)
      .then(function (r) { return r.items || []; });
  };

  Client.prototype.models = function (project, type) {
    var q = type ? "?type=" + encodeURIComponent(type) : "";
    return this._call("GET", "/jobs/" + encodeURIComponent(project) + "/models" + q)
      .then(function (r) { return r.models || []; });
  };

  Client.prototype.generate = function (options) {
    var o = options || {};
    var body = { model: o.model, prompt: o.prompt || "" };
    ["params", "label", "input_item_codes", "start_image_code", "end_image_code",
      "reference_image_codes"].forEach(function (k) { if (o[k] !== undefined) body[k] = o[k]; });
    return this._call("POST", "/jobs/" + encodeURIComponent(o.project) + "/generate", body);
  };

  // Waits for a run: images take seconds, video a few minutes.
  // onProgress(status) is called while it runs, if given.
  Client.prototype.wait = function (queueCode, onProgress) {
    var self = this;
    var delay = 2000;
    return new Promise(function (resolve, reject) {
      (function poll() {
        self._call("GET", "/queue/" + encodeURIComponent(queueCode)).then(function (q) {
          if (q.status === "complete") {
            (q.items || []).forEach(function (i) { i.kind = kindOf(i.name); });
            return resolve(q);
          }
          if (q.status === "error") return reject(LoftError(q.error || "The run failed. Its tokens were returned."));
          if (onProgress) onProgress(q.status);
          setTimeout(poll, delay);
          delay = Math.min(delay * 1.3, 10000);
        }, reject);
      })();
    });
  };

  Client.prototype.fileUrl = function (itemCode) {
    var self = this;
    if (this._files[itemCode]) return Promise.resolve(this._files[itemCode]);
    return this._call("GET", "/items/" + encodeURIComponent(itemCode) + "/file", undefined, true)
      .then(function (blob) {
        self._files[itemCode] = URL.createObjectURL(blob);
        return self._files[itemCode];
      });
  };

  window.Loft = {
    version: "2026-12-02.1",
    init: function (options) { return new Client(options); },
    LoftError: LoftError,
  };
})();
