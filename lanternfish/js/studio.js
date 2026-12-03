// The studio: make images and video with the models in the person's Loft
// account. Projects, models, prices, runs and files all come from Loft; this
// page only shows them.
(function () {
  "use strict";

  var lf = window.lanternfish, loft = lf.loft, el = lf.el;
  var $ = function (id) { return document.getElementById(id); };
  var TYPES = { image: "text_to_image", video: "text_to_video" };
  var FROM_IMAGE = { image: "image_to_image", video: "image_to_video" };
  var SHOWN = ["aspect_ratio", "resolution", "duration"];   // settings worth a control; the rest keep defaults
  var NEW = "__new__";

  var make = "image", models = [];
  var start = null;          // the start image, once added to the project: {file, project, code}

  function type() { return ($("start").files.length ? FROM_IMAGE : TYPES)[make]; }
  function model() { return models.filter(function (m) { return m.model === $("model").value; })[0]; }

  function say(id, text) {
    $(id).textContent = text || "";
    $(id).hidden = !text;
  }

  // ── signed in or not ──────────────────────────────────────────────────────

  function show() {
    $("gate").hidden = loft.signedIn;
    $("signed-in").hidden = !loft.signedIn;
    if (!loft.signedIn) return;
    $("who").textContent = loft.organization ? loft.organization.name : "";
    loadProjects();
  }

  $("gate-sign-in").onclick = function () { loft.signIn().catch(function (e) { alert(e.message); }); };

  // ── projects ──────────────────────────────────────────────────────────────

  function loadProjects(select) {
    return loft.projects().then(function (projects) {
      var list = $("project");
      list.replaceChildren();
      projects.forEach(function (p) { list.add(new Option(p.name, p.code)); });
      list.add(new Option("New project…", NEW));
      var keep = select || localStorage.getItem("lanternfish:project");
      if (projects.some(function (p) { return p.code === keep; })) list.value = keep;
      localStorage.setItem("lanternfish:project", list.value);
      return Promise.all([loadModels(), loadWork()]);
    }, function (e) { say("error", e.message); });
  }

  $("project").onchange = function () {
    if ($("project").value !== NEW) {
      localStorage.setItem("lanternfish:project", $("project").value);
      return Promise.all([loadModels(), loadWork()]);
    }
    var name = prompt("Name the new project");
    if (!name) {
      $("project").value = localStorage.getItem("lanternfish:project") || $("project").options[0].value;
      return;
    }
    loft.createProject(name).then(function (p) { loadProjects(p.code); }, function (e) {
      say("error", e.message);
      $("project").value = localStorage.getItem("lanternfish:project") || $("project").options[0].value;
    });
  };

  // ── models, settings and the price ────────────────────────────────────────

  function loadModels() {
    var wanted = type();
    $("model").replaceChildren();
    $("params").replaceChildren();
    $("model-about").textContent = "Loading…";
    return loft.models($("project").value, wanted).then(function (list) {
      models = list;
      list.forEach(function (m) { $("model").add(new Option(m.name, m.model)); });
      var preferred = list.filter(function (m) { return (m.default || []).indexOf(wanted) >= 0; })[0];
      if (preferred) $("model").value = preferred.model;
      if (!list.length) {
        $("model-about").textContent = "No " + make + " models" + ($("start").files.length ? " that start from an image" : "") +
          " in this project.";
      }
      showModel();
    }, function (e) { $("model-about").textContent = e.message; });
  }

  function showModel() {
    var m = model();
    $("params").replaceChildren();
    $("go").disabled = !m;
    if (!m) { $("cost").textContent = ""; return; }
    $("model-about").textContent = m.description || "";
    SHOWN.forEach(function (key) {
      var p = (m.params || {})[key];
      if (!p || !p.values) return;
      var select = el("select", { "data-param": key });
      p.values.forEach(function (v, i) {
        var label = p.labels && p.labels[i] != null ? p.labels[i] : String(v);
        select.add(new Option(label, JSON.stringify(v), false, v === p.default));
      });
      select.onchange = showCost;
      var field = el("div", { class: "field" });
      field.append(el("label", {}, p.title || key), select);
      $("params").append(field);
    });
    showCost();
  }

  function showCost() {
    var m = model();
    var text = m && m.price ? loft.priceText(m.price) : "";
    if (text && loft.feePercent) text += " + " + loft.feePercent + "%";
    $("cost").textContent = text ? text + " · returned if it fails" : "";
  }

  $("model").onchange = showModel;
  $("start").onchange = function () { start = null; loadModels(); };
  document.querySelectorAll("[data-make]").forEach(function (b) {
    b.onclick = function () {
      make = b.dataset.make;
      document.querySelectorAll("[data-make]").forEach(function (x) { x.setAttribute("aria-pressed", String(x === b)); });
      loadModels();
    };
  });

  // ── making something ──────────────────────────────────────────────────────

  function settings() {
    var out = {};
    $("params").querySelectorAll("select").forEach(function (s) { out[s.dataset.param] = JSON.parse(s.value); });
    return out;
  }

  // The start image goes into the project once, and is reused until another is picked.
  function startImage(project) {
    var file = $("start").files[0];
    if (!file) return Promise.resolve(null);
    if (start && start.file === file && start.project === project) return Promise.resolve(start.code);
    return loft.addFiles(project, [file]).then(function (added) {
      start = { file: file, project: project, code: added[0].code };
      return start.code;
    });
  }

  $("form").onsubmit = function (e) {
    e.preventDefault();
    var m = model(), project = $("project").value, prompt = $("prompt").value.trim();
    if (!m || !prompt) return;
    say("error", "");
    say("status", "Starting…");
    $("go").disabled = true;
    var card = pendingCard(prompt, m.name);
    startImage(project).then(function (code) {
      var options = { project: project, model: m.model, prompt: prompt, params: settings() };
      if (code) Object.assign(options, loft.imageInput(m, code));
      return loft.generate(options);
    }).then(function (run) {
      lf.refreshBalance();
      return loft.wait(run.queue_code, function (status) {
        say("status", status === "running" ? "Making it…" : "Waiting its turn…");
      });
    }).then(function (done) {
      var item = done.items[0];
      return fill(card, { code: item.code, kind: item.kind, prompt: prompt, model: m.name });
    }).catch(function (err) {
      card.remove();
      say("error", err.message);                  // Loft's message is written for the person: show it as it is
    }).then(function () {
      say("status", "");
      $("go").disabled = false;
      lf.refreshBalance();
    });
  };

  // ── the project's work ────────────────────────────────────────────────────

  function pendingCard(prompt, modelName) {
    var empty = $("work").querySelector(".empty");
    if (empty) empty.remove();
    var card = el("article", { class: "card pending" });
    var meta = el("div", { class: "meta" });
    meta.append(el("p", {}, prompt), document.createTextNode(modelName));
    card.append(el("div", { class: "media" }), meta);
    $("work").prepend(card);
    return card;
  }

  function fill(card, item) {
    card.classList.remove("pending");
    return loft.fileUrl(item.code).then(function (url) {
      var media = card.querySelector(".media");
      var shown = item.kind === "video"
        ? el("video", { src: url, muted: "", loop: "", autoplay: "", playsinline: "" })
        : el("img", { src: url, alt: item.prompt || "" });
      if (item.kind === "video") shown.muted = true;
      media.replaceChildren(shown);
    }, function () {
      card.querySelector(".media").textContent = "Couldn't load it";
    });
  }

  // Model names for the history, from Loft's public catalogue (fetched once).
  var names = null;
  function modelNames() {
    names = names || loft.prices().then(function (c) {
      var out = {};
      (c.models || []).forEach(function (m) { out[m.model] = m.name; });
      return out;
    }, function () { return {}; });
    return names;
  }

  function loadWork() {
    var box = $("work");
    box.replaceChildren();
    return Promise.all([loft.items($("project").value, { limit: 24 }), modelNames()]).then(function (got) {
      var items = got[0], name = got[1];
      if (!items.length) {
        box.append(el("p", { class: "empty" }, "Nothing yet. What you make shows up here, and in your Loft project."));
        return;
      }
      items.forEach(function (item) {
        var card = el("article", { class: "card pending" });
        var meta = el("div", { class: "meta" });
        meta.append(el("p", {}, item.prompt || item.name), document.createTextNode(item.model ? name[item.model] || item.model : "Added by you"));
        card.append(el("div", { class: "media" }), meta);
        box.append(card);
        fill(card, item);
      });
    }, function (e) { box.append(el("p", { class: "empty" }, e.message)); });
  }

  loft.onChange(show);
  lf.ready.then(show, function (e) { say("error", e.message); show(); });
})();
